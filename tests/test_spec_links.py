"""`deprecify diff --code`: linking spec changes to the lines of code they reach."""

import ast
import copy
import json
from pathlib import Path

import pytest
from tree_sitter import Parser
from typer.testing import CliRunner

from deprecify.cli import app
from deprecify.links import link
from deprecify.links.js_fields import js_sent
from deprecify.links.match import route_of
from deprecify.links.python_fields import python_sent
from deprecify.links.reader import SentReader
from deprecify.links.routes import build, singular, split
from deprecify.links.sdk import calls_api
from deprecify.links.sent import UNKNOWN, Sent, field_of, status
from deprecify.models import CallSite
from deprecify.openapi import Change, diff_documents
from deprecify.scanner import scan
from deprecify.scanner.javascript.grammar import grammar_for

runner = CliRunner()
BODY = {
    "type": "object",
    "properties": {
        "email": {"type": "string"},
        "legacy_flag": {"type": "boolean"},
        "items": {"type": "array", "items": {"type": "object", "properties": {
            "price": {"type": "string"}, "old_tax": {"type": "string"}}}},
    },
}  # fmt: skip
OLD = {
    "openapi": "3.1.0",
    "info": {"title": "Payments", "version": "1"},
    "servers": [{"url": "https://api.stripe.com/"}],
    "paths": {
        "/v1/customers": {
            "post": {"requestBody": {"content": {"application/json": {"schema": BODY}}}},
            "get": {"parameters": [{"name": "limit", "in": "query", "schema": {}}]},
        },
        "/v1/customers/{customer}": {"get": {}, "post": {}, "delete": {}},
        "/v1/customers/search": {"get": {}},
        "/v1/payment_intents/{intent}/confirm": {"post": {}},
        "/v1/invoices/upcoming": {"get": {}},
    },
}


def _new() -> dict:
    new = copy.deepcopy(OLD)
    props = new["paths"]["/v1/customers"]["post"]["requestBody"]["content"]["application/json"]
    del props["schema"]["properties"]["legacy_flag"]
    del props["schema"]["properties"]["items"]["items"]["properties"]["old_tax"]
    props["schema"]["required"] = ["email"]
    del new["paths"]["/v1/invoices/upcoming"]
    new["paths"]["/v1/customers"]["get"]["deprecated"] = True
    return new


PYTHON = """import requests
import stripe

stripe.Customer.create(email="a@example.com", legacy_flag=True)
stripe.Customer.create(email="b@example.com")
stripe.Customer.create(description="no email")
stripe.Customer.create(**options)
stripe.Customer.create(email="c@example.com", items=[{"price": "p", "old_tax": "t"}])
stripe.Customer.create(email="d@example.com", items=line_items)
stripe.Invoice.upcoming(customer="cus_1")
stripe.Customer.list(limit=3)
stripe.Customer.retrieve("cus_1")
requests.post("https://api.stripe.com/v1/customers", data={"legacy_flag": 1, "email": "x"})
requests.post("https://api.stripe.com/v1/customers", json=payload)
"""
JS = """import Stripe from "stripe";
const stripe = new Stripe(key);
const URL = "https://api.stripe.com/v1/customers";
await stripe.customers.create({ email: "a@example.com", legacy_flag: true });
await stripe.customers.create({ email, ...rest });
await fetch(URL, { method: "POST", body: JSON.stringify({ legacy_flag: 1, email: "x" }) });
await fetch(URL, { method: "POST", headers: {} });
"""


def _repo(tmp_path: Path) -> Path:
    (tmp_path / "billing.py").write_text(PYTHON, encoding="utf-8")
    (tmp_path / "billing.js").write_text(JS, encoding="utf-8")
    return tmp_path


def _reached(tmp_path: Path, provider=None) -> dict:
    report = diff_documents(OLD, _new())
    code = link(report, OLD, _new(), scan(_repo(tmp_path)), provider)
    return {
        (r.change.rule, r.change.where): {(p.file, p.line): p.status for p in r.places}
        for r in code.reaches
    } | {"_coverage": (code.provider, code.linked, code.unlinked)}


def test_a_removed_field_points_at_the_lines_that_send_it(tmp_path):
    reached = _reached(tmp_path)
    assert reached[("request-property-removed", "request body: legacy_flag")] == {
        ("billing.py", 4): "sends it",
        ("billing.py", 7): "may send it",  # **options
        ("billing.py", 13): "sends it",  # requests, data={...}
        ("billing.py", 14): "may send it",  # json=payload
        ("billing.js", 4): "sends it",
        ("billing.js", 5): "may send it",  # ...rest
        ("billing.js", 6): "sends it",  # fetch with JSON.stringify({...})
    }
    nested = reached[("request-property-removed", "request body: items[].old_tax")]
    assert nested == {("billing.py", 7): "may send it", ("billing.py", 8): "sends it",
                      ("billing.py", 9): "may send it", ("billing.py", 14): "may send it",
                      ("billing.js", 5): "may send it"}  # fmt: skip


def test_a_new_required_field_points_at_the_lines_that_lack_it(tmp_path):
    lacking = _reached(tmp_path)[("property-now-required", "request body: email")]
    assert lacking[("billing.py", 6)] == "doesn't send it"
    assert lacking[("billing.py", 7)] == "may not send it"
    assert ("billing.py", 5) not in lacking and ("billing.js", 4) not in lacking
    assert lacking[("billing.js", 7)] == "doesn't send it"  # fetch without a body


def test_operation_changes_reach_every_call(tmp_path):
    reached = _reached(tmp_path)
    assert reached[("operation-removed", "operation")] == {("billing.py", 10): "calls it"}
    assert reached[("operation-deprecated", "operation")] == {("billing.py", 11): "calls it"}
    provider, linked, unlinked = reached["_coverage"]
    assert provider == "stripe" and unlinked == 0 and linked == 15


def test_without_a_known_provider_only_raw_http_calls_are_linked(tmp_path):
    spec = copy.deepcopy(OLD)
    spec["servers"] = [{"url": "https://payments.example.com/"}]
    code = link(diff_documents(spec, spec), spec, spec, scan(_repo(tmp_path)))
    assert (code.provider, code.linked, code.unlinked) == (None, 0, 0)
    spec["servers"] = []
    report = diff_documents(spec, _new())
    code = link(report, spec, _new(), scan(_repo(tmp_path)))
    assert code.provider == "stripe"  # from the new version's servers


@pytest.mark.parametrize(
    ("symbol", "expected"),
    [
        ("stripe.Customer.create", "POST /v1/customers"),
        ("stripe.Customer.list", "GET /v1/customers"),
        ("stripe.Customer.retrieve", "GET /v1/customers/{}"),
        ("stripe.Customer.modify", "POST /v1/customers/{}"),
        ("stripe.Customer.delete", "DELETE /v1/customers/{}"),
        ("stripe.Customer.search", "GET /v1/customers/search"),
        ("stripe.PaymentIntent.confirm", "POST /v1/payment_intents/{}/confirm"),
        ("stripe.StripeClient().v1.customers.create", "POST /v1/customers"),
        ("stripe().paymentIntents.confirm", "POST /v1/payment_intents/{}/confirm"),
        ("com.stripe.model.Customer.retrieve", "GET /v1/customers/{}"),
        ("stripe.Customer.archive", None),  # no such operation
        ("stripe.Charge.create", None),  # not in this spec
        ("stripe.Customer", None),
    ],
)
def test_sdk_methods_match_operations_by_name(symbol, expected):
    route = route_of(CallSite("a.py", 1, symbol, "call"), build(OLD))
    assert (route.key if route else None) == expected


@pytest.mark.parametrize(
    ("symbol", "expected"),
    [
        ("POST https://api.stripe.com/v1/customers", "POST /v1/customers"),
        ("GET https://api.stripe.com/v1/customers/cus_123", "GET /v1/customers/{}"),
        ("GET https://api.stripe.com/v1/customers/search", "GET /v1/customers/search"),
        ("GET https://api.stripe.com/v1/customers/", "GET /v1/customers"),
        ("PUT https://api.stripe.com/v1/customers", None),
        ("HTTP https://api.stripe.com/v1/customers", None),
        ("POST https://evil.example/v1/customers", None),
    ],
)
def test_http_calls_match_operations_by_url(symbol, expected):
    route = route_of(CallSite("a.py", 1, symbol, "http"), build(OLD))
    assert (route.key if route else None) == expected


def test_server_paths_are_taken_off_urls():
    spec = {"servers": [{"url": "https://api.openai.com/v1"}],
            "paths": {"/chat/completions": {"post": {}}}}  # fmt: skip
    routes = build(spec)
    site = CallSite("a.py", 1, "POST https://api.openai.com/v1/chat/completions", "http")
    assert route_of(site, routes).key == "POST /chat/completions" and routes.provider == "openai"
    sdk = CallSite("a.py", 1, "openai.OpenAI().beta.chat.completions.create", "call")
    assert route_of(sdk, routes).key == "POST /chat/completions"  # "beta" isn't a resource
    assert build({"servers": [{"url": "https://{region}.example.com/{v}"}]}).bases == [("", "")]


def test_words_meet_in_one_form():
    assert split("PaymentIntent") == split("payment_intents") == split("payment-intents")
    assert [singular(w) for w in ("batches", "policies", "address", "news")] == [
        "batch", "policy", "address", "new",
    ]  # fmt: skip


def test_only_methods_count_as_calls():
    assert calls_api(CallSite("a.py", 1, "openai.OpenAI().models.list", "call"))
    assert calls_api(CallSite("a.py", 1, "GET https://api.openai.com/v1/models", "http"))
    for symbol in (
        "openai.OpenAI",
        "openai.types.chat.ChatCompletion",
        "stripe.Customer",
        "openai.types.chat.ChatCompletion.model_validate",
        "openai._models.construct",
    ):
        assert not calls_api(CallSite("a.py", 1, symbol, "call"))
    assert not calls_api(CallSite("a.py", 1, "openai.OpenAI().models", "reference"))


def test_status_rules():
    def change(rule: str, where: str) -> Change:
        return Change("breaking", rule, "POST /x", where, "")

    removed = change("request-property-removed", "request body: input[]")
    assert status(removed, Sent({"input"}, set(), {"input"})) is None  # input="hi"
    assert status(removed, Sent({"input"})) == "may send it"
    assert status(removed, UNKNOWN) == "may send it"
    assert status(change("response-property-removed", "response 200: id"), Sent()) == "calls it"
    assert field_of(change("parameter-removed", "parameter query.limit")) == "limit"
    assert field_of(change("parameter-removed", "parameter header.Idempotency-Key")) is None
    where = "request body: items (variant 1)[] (Item) (Tools).tools[]"
    assert field_of(change("request-variant-removed", where)) == "items[].tools[]"


def test_the_command_shows_your_code(tmp_path):
    old, new = tmp_path / "old.json", tmp_path / "new.yaml"
    old.write_text(json.dumps(OLD), encoding="utf-8")
    new.write_text(json.dumps(_new()), encoding="utf-8")
    repo = _repo(tmp_path / "repo") if (tmp_path / "repo").mkdir() is None else None
    result = runner.invoke(app, ["diff", str(old), str(new), "--code", str(repo)])
    assert result.exit_code == 0, result.output
    assert "YOUR CODE: 5 changes reach" in result.output
    assert "billing.py:4  sends it" in result.output
    assert "Linked 15 of 15 calls (stripe SDK and HTTP calls)" in result.output
    args = ["diff", str(old), str(new), "--code", str(repo)]
    markdown = runner.invoke(app, [*args, "-f", "markdown"])
    assert "### Your code: 5 changes reach" in markdown.output
    data = json.loads(runner.invoke(app, [*args, "--json"]).output)
    assert data["code"]["provider"] == "stripe" and data["code"]["linked_calls"] == 15
    assert data["code"]["reaches"][0]["places"][0]["status"]


def test_fail_on_counts_only_changes_that_reach_your_code(tmp_path):
    old, new = tmp_path / "old.json", tmp_path / "new.json"
    old.write_text(json.dumps(OLD), encoding="utf-8")
    new.write_text(json.dumps(_new()), encoding="utf-8")
    (tmp_path / "repo").mkdir()
    (tmp_path / "repo" / "app.py").write_text(
        "import stripe\nstripe.Customer.search()\n", encoding="utf-8"
    )
    args = ["diff", str(old), str(new), "--fail-on", "breaking"]
    assert runner.invoke(app, args).exit_code == 1
    assert runner.invoke(app, [*args, "--code", str(tmp_path / "repo")]).exit_code == 0
    assert runner.invoke(app, [*args, "--code", str(tmp_path / "nope")]).exit_code == 2
    result = runner.invoke(app, [*args, "--provider", "acme"])
    assert result.exit_code == 2 and "unknown provider" in result.output


def _py(code: str, name: str, http: bool = False):
    return python_sent(ast.parse(code), 1, name, http)


def _js(code: str, name: str, http: bool = False):
    return js_sent(Parser(grammar_for("a.ts")).parse(code.encode()).root_node, 1, name, http)


@pytest.mark.parametrize(
    ("code", "name", "http", "paths", "unknown"),
    [
        ("c.create(a=1, extra_body={'b': 2}, timeout=3, extra_headers={})", "create", False,
         {"a", "b"}, set()),
        ("c.create(params={'limit': 3})", "create", False, {"limit"}, set()),
        ("c.create({'email': 'x', **more})", "create", False, {"email"}, {""}),
        ("c.create(cus_id, email='x')", "create", False, {"email"}, set()),  # an ID
        ("c.create(cus_id)", "create", False, set(), {""}),  # an ID, or the whole request
        ("c.create(m=dict(role='u', **k), t=[*xs, {'n': 1}])", "create", False,
         {"m", "m.role", "t", "t[].n"}, {"m", "t[]"}),
        ("c.create(m={k: 1})", "create", False, {"m"}, {"m"}),
        ("requests.request('POST', u, json={'a': {'b': [1]}})", "request", True,
         {"a", "a.b"}, set()),
        ("requests.post(u, {'a': 1}, headers={'x': 1})", "post", True, {"a"}, set()),
        ("requests.post(u, json=body)", "post", True, set(), {""}),
        ("requests.get(u)", "get", True, set(), set()),
        ("other(u)", "post", True, set(), {""}),  # no such call on the line: unknown
    ],
)  # fmt: skip
def test_python_fields(code, name, http, paths, unknown):
    sent = _py(code, name, http)
    assert sent.paths == paths and sent.open == unknown


@pytest.mark.parametrize(
    ("code", "name", "http", "paths", "unknown"),
    [
        ("c.create({ a: 1, b, ['c']: 2, d() {}, 'e': [ { f: 1 }, ...rest ] })", "create", False,
         {"a", "b", "d", "e", "e[].f"}, {"", "b", "e[]"}),
        ("c.create(id, { a: (1 as number) })", "create", False, {"a"}, set()),
        ("c.create(id, params)", "create", False, set(), {""}),
        ("axios.post(u, { a: 1 })", "post", True, {"a"}, set()),
        ("axios.post(u, payload)", "post", True, set(), {""}),
        ("got.post(u, { json: { a: 1 }, headers: {} })", "post", True, {"a"}, set()),
        ("fetch(u, init)", "fetch", True, set(), {""}),
        ("fetch(u, { ...init, method: 'POST' })", "fetch", True, set(), {""}),
        ("fetch(u, { body: JSON.stringify(data) })", "fetch", True, set(), {""}),
        ("fetch(u)", "fetch", True, set(), set()),
        ("other(u)", "fetch", True, set(), {""}),
    ],
)  # fmt: skip
def test_javascript_fields(code, name, http, paths, unknown):
    sent = _js(code, name, http)
    assert sent.paths == paths and sent.open == unknown


def test_unreadable_files_and_java_calls_are_unknown(tmp_path):
    (tmp_path / "Bad.py").write_text("def (:\n", encoding="utf-8")
    (tmp_path / "App.java").write_text("class App {}\n", encoding="utf-8")
    reader = SentReader(tmp_path)
    for file in ("Bad.py", "App.java", "missing.py"):
        assert reader.sent(CallSite(file, 1, "x.create", "call")) is UNKNOWN
