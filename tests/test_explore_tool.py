"""tools/explore.py: what a public report may say about somebody's project, and its card."""

from __future__ import annotations

import json
import re
import tomllib

import pytest
from made_up_keys import KEYS, seen

from deprecify.audit import audit
from deprecify.audit.parts import part
from tools import explore


@pytest.mark.parametrize(
    ("path", "area"),
    [
        ("mem0/llms/base.py", "code"),
        ("src/latest.py", "code"),
        ("src/attestation.py", "code"),
        ("tests/test_client.py", "tests"),
        ("python/packages/autogen-ext/tests/test_x.py", "tests"),
        ("src/client.test.ts", "tests"),
        ("pkg/store_test.go", "tests"),
        ("integrations/vercel-ai-sdk/config/test-config.ts", "tests"),
        ("examples/chat.py", "examples"),
        ("sample_apps/movies/src/a.ts", "examples"),
        ("docs/guide/setup.py", "docs"),
        ("integration_tests/conftest.py", "tests"),
        ("pkg/conftest.py", "tests"),
        ("anthropic-examples/src/main/java/AnthropicChatModelTest.java", "tests"),
        ("src/main/java/app/Latest.java", "code"),
    ],
)
def test_area(path, area):
    assert part(path) == area


ENTRY = {"repo": "acme/Bot", "commit": "a" * 40, "about": "A bot"}


@pytest.fixture
def told(tmp_path):
    """The public report on a project with a leaked key, an unsafe query and a licence rule."""
    app = f'import openai\n\nopenai.api_key = "{KEYS["openai"]}"\nopenai.ChatCompletion.create()\n'
    app += 'def find(db, name):\n    db.execute(f"SELECT * FROM t WHERE name = {name}")\n'
    (tmp_path / "app.py").write_text(app, encoding="utf-8")
    rules = '[licences]\naudience = "website"\n[licences.rules]\nMIT = "block"\n'
    (tmp_path / "deprecify.toml").write_text(rules, encoding="utf-8")
    result = audit(tmp_path, remember=False, offline=True)
    assert {"code", "shutdown"} <= {p.kind for p in result.problems}
    return explore.public(result, ENTRY, None)


def test_nothing_private_is_in_a_public_report(told):
    text = explore.lines(told)
    assert json.loads(text) == json.loads(json.dumps(told))
    assert {p["kind"] for p in told["problems"]} == {"shutdown"} and told["public"]
    assert "code" not in told["checked"] and "licence" not in told["checked"]
    assert not any(seen(key, text) for key in KEYS.values()) and "SELECT" not in text
    assert '"conflict"' not in text


def test_the_card_counts_what_the_report_has(told):
    card = explore.card(ENTRY, told, "2026-12-01T09:00:00Z")
    assert (card["slug"], card["problems"], card["own"]) == ("acme--bot", 1, 1)
    assert card["score"] == told["score"]["now"] and card["since"] is None
    assert sum(card["severities"].values()) == sum(card["kinds"].values()) == 1


def test_each_week_says_what_changed(told, tmp_path):
    old = json.loads(json.dumps(told)) | {"as_of": "2020-01-01"}
    old["days"][0]["date"] = "2020-01-01"
    old["problems"].append(old["problems"][0] | {"id": "shutdown:gone", "title": "Gone now"})
    (tmp_path / "again").mkdir()
    (tmp_path / "again/app.py").write_text("import openai\n", encoding="utf-8")
    new = explore.public(audit(tmp_path / "again", remember=False, offline=True), ENTRY, old)
    assert [day["date"] for day in new["days"]] == ["2020-01-01", new["as_of"]]
    assert new["days"][1]["gone_count"] == 2 and new["days"][1]["new_count"] == 0
    assert explore.card(ENTRY, new, "")["since"]["gone"] == 2


def test_the_reports_on_the_website_are_public_ones():
    """Every project in the list has its report in the repository, and none says too much."""
    listed = tomllib.loads(explore.LIST.read_text(encoding="utf-8"))["repo"]
    cards = json.loads(explore.CARDS.read_text(encoding="utf-8"))
    assert [one["repo"] for one in cards] == [entry["repo"] for entry in listed]
    assert {path.stem for path in explore.OUT.iterdir()} == {one["slug"] for one in cards}
    for one, entry in zip(cards, listed, strict=True):
        text = (explore.OUT / f"{one['slug']}.json").read_text(encoding="utf-8")
        report = json.loads(text)
        assert not {p["kind"] for p in report["problems"]} & explore.PRIVATE, one["repo"]
        assert report["public"] and not report["ignored"]
        assert report["repo"]["commit"] == one["commit"] == entry["commit"]
        assert (one["score"], one["problems"]) == (report["score"]["now"], len(report["problems"]))
        assert "code" not in report and not re.search(r"/(Users|home|private|tmp)/[a-z]", text)
        assert not any("result" in p or "rule" in p for p in report["packages"])
