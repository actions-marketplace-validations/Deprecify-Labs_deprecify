"""What the page asks about packages: comparing two versions, the notices file, and the rules
for licences. The registry is a stand-in (tests/registries.py)."""

import pytest
from starlette.testclient import TestClient

from deprecify import settings
from deprecify.audit import audit
from deprecify.fix.titles import title
from deprecify.ui import serve
from deprecify.ui.fixes import Fixes
from deprecify.ui.server import create_app
from deprecify.ui.state import State
from tests.test_dashboard import BASE, TOKEN, _scanned
from tests.test_fix_page import ready

OLD = {
    "licence": "AGPL-3.0-only",
    "files": {"web_kit/__init__.py": "def start(): ...\ndef stop(): ...\n"},
}
NEW = {"licence": "AGPL-3.0-only", "files": {"web_kit/__init__.py": "def start(): ...\n"}}
SPARE = {"licence": "MIT", "files": {"spare/__init__.py": ""}}
ID = "outdated:pypi:web-kit"


@pytest.fixture
def page(tmp_path, registry):
    registry(pypi={"web-kit": {"1.0": OLD, "4.0": NEW}, "spare": {"1.0": SPARE}})
    root = tmp_path / "shop"
    root.mkdir()
    for name, text in {
        "requirements.txt": "web-kit==1.0\nspare==1.0\n",
        "app.py": "from web_kit import start, stop\n\nstart()\nstop()\n",
    }.items():
        (root / name).write_text(text, encoding="utf-8")
    state = State(root, [], run=lambda root, exclude, say: audit(
        root, exclude=exclude, say=say, remember=False))  # fmt: skip
    state.rescan()
    _scanned(state)
    fixes = Fixes(state, sandbox=lambda: None)
    app = create_app(state, TOKEN, serve.allowed_hosts("127.0.0.1", 8787), fixes)
    client = TestClient(app, base_url=BASE, headers={"Authorization": f"Bearer {TOKEN}"})
    client.root, client.state = root, state
    yield client
    fixes.discard({})


def test_two_versions_are_compared_by_the_names_this_code_uses(page):
    found = page.post("/api/compare", json={"problem": ID}).json()
    assert (found["have"], found["to"], found["looked"], found["lines"]) == ("1.0", "4.0", 2, 1)
    assert [one["name"] for one in found["gone"]] == ["web_kit.stop"]
    assert found["gone"][0]["places"] == [{"file": "app.py", "line": 1}]


@pytest.mark.parametrize("body", [{}, {"problem": "outdated:pypi:none"}, [ID], {"problem": None}])
def test_a_comparison_that_makes_no_sense(page, body):
    answer = page.post("/api/compare", json=body)
    assert answer.status_code == 400 and answer.json()["error"]


def test_nothing_is_asked_when_look_ups_are_off(page, asked):
    settings.save(settings.Settings(lookups=False))
    asked.clear()
    answer = page.post("/api/compare", json={"problem": ID})
    assert answer.status_code == 400 and "Settings" in answer.json()["error"]
    assert asked == []


def test_a_fix_says_which_names_the_new_version_no_longer_has(page):
    page.post("/api/fix", json={"problems": [ID]})
    now = ready(page)
    assert (now["state"], now["title"]) == ("ready", "Upgrade web-kit to 4.0")
    assert [(n["file"], n["line"]) for n in now["notes"]] == [("app.py", 1)]
    assert "doesn't have web_kit.stop" in now["notes"][0]["message"]


def test_an_unused_package_is_taken_out(page):
    page.post("/api/fix", json={"problems": ["unused:pypi:spare"]})
    now = ready(page)
    assert (now["title"], now["left"]) == ("Remove spare", {})
    assert [(f["file"], f["added"], f["removed"]) for f in now["files"]] == [
        ("requirements.txt", 0, 1)]  # fmt: skip


def test_the_notices_file(page):
    answer = page.get("/api/notices")
    assert answer.headers["content-type"].startswith("text/plain")
    assert "web-kit 1.0" in answer.text and "not legal advice" in answer.text
    assert page.get("/api/notices", headers={"Authorization": ""}).status_code == 401


def _result(page):
    _scanned(page.state)
    report = page.get("/api/report").json()
    row = next(row for row in report["packages"] if row["name"] == "web-kit")
    return report["licences"]["audience"], report["licences"]["chosen"], row["result"]


def test_who_uses_the_app_and_the_projects_own_rules(page):
    assert _result(page) == ("website", False, "conflict")
    assert page.post("/api/licences", json={"audience": "team"}).status_code == 200
    assert _result(page) == ("team", True, "look")
    page.post("/api/licences", json={"licence": "AGPL-3.0", "rule": "block"})
    assert _result(page)[2] == "conflict"
    page.post("/api/licences", json={"licence": "AGPL-3.0", "rule": "allow"})
    assert _result(page)[2] == "allowed"
    page.post("/api/licences", json={"licence": "AGPL-3.0", "rule": ""})
    assert _result(page)[2] == "look"
    said = (page.root / "deprecify.toml").read_text(encoding="utf-8")
    assert "[licences]" in said and 'audience = "team"' in said and "AGPL" not in said


@pytest.mark.parametrize("body", [
    {"audience": "everyone"}, {"licence": "MIT", "rule": "ban"}, {"licence": "", "rule": "allow"},
])  # fmt: skip
def test_a_rule_that_makes_no_sense(page, body):
    assert page.post("/api/licences", json=body).status_code == 400
    assert not (page.root / "deprecify.toml").exists()


def test_titles(page):
    problems = {p.id: p for p in page.state.audit.problems}
    outdated, unused = problems[ID], problems["unused:pypi:spare"]
    assert title([outdated], {}) == "Upgrade web-kit to 4.0"
    outdated.recipes = ["openai-python-v1"]
    assert title([outdated], {}) == "Upgrade web-kit to 4.0"  # it goes further than the recipe
    assert title([unused], {}) == "Remove spare"
    assert title([outdated, unused], {}) == "Fix 2 problems found by Deprecify"
