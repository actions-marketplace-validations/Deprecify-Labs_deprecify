"""The audit behind the dashboard: problems, the score, what a project ignores, saved days."""

import json
from datetime import date

import pytest

from deprecify.audit import audit, saved, to_dict
from deprecify.audit.choices import Ignore, parse, read
from deprecify.audit.choices_edit import save, with_ignore, with_skip, without_ignore
from deprecify.audit.history import changes
from deprecify.audit.parts import part
from deprecify.audit.problem import Place, Problem
from deprecify.audit.repo import describe, web_address
from deprecify.audit.score import from_points, points, score

TODAY = date(2026, 12, 25)
APP = """import openai
from openai import OpenAI

openai.ChatCompletion.create(model="gpt-4-32k", messages=[])
client = OpenAI()
client.models.list()
"""


@pytest.fixture
def repo(tmp_path):
    root = tmp_path / "shop"
    (root / "tests").mkdir(parents=True)
    (root / "app.py").write_text(APP, encoding="utf-8")
    (root / "tests/test_app.py").write_text(
        'MODEL = "gpt-3.5-turbo-0301"\nimport openai\n', encoding="utf-8"
    )
    (root / "billing.py").write_text(
        "import stripe\nstripe.Customer.create(email='a@b.c')\n", encoding="utf-8"
    )
    (root / "requirements.txt").write_text("openai==0.28.1\nstripe>=7\n", encoding="utf-8")
    return root


def _problem(severity="high", file="app.py", **more) -> Problem:
    about = {"id": f"x:{severity}", "kind": "security", "title": "T", "subject": "s", "why": "w"}
    about |= {"severity": severity, "places": [Place(file, 1, "", part(file))]}
    return Problem(**{**about, **more})


def test_problems_say_what_when_where_and_what_to_do(repo):
    found = audit(repo, as_of=TODAY)
    by_id = {p.id: p for p in found.problems}
    old = by_id["shutdown:openai-models-2025-06-06"]
    assert (old.severity, old.when, old.breaks, old.part) == ("critical", "Already off", 1, "code")
    assert old.places == [Place("app.py", 4, "gpt-4-32k", "code")]
    assert old.recipes == ["model-ids"] and old.source.startswith("https://")
    # gpt-4o, which OpenAI named, is being retired itself: say the one after it.
    assert old.fix.startswith("Use gpt-") and "gpt-4o, but it is retired too" in old.fix
    module = by_id["shutdown:openai-python-v1-module-api"]
    assert (module.severity, module.when) == ("medium", "Breaks on upgrade")  # pinned below 1.0
    assert "openai 0.28.1" in module.details["Your version"]
    assert by_id["shutdown:openai-models-2024-09-13"].part == "tests"
    assert found.problems[0].part == "code", "the app's own code comes before its tests"


def test_the_score_falls_fast_then_slowly_and_only_100_means_nothing(repo):
    assert score([]) == 100 and from_points(0.1) == 99 and from_points(5000) == 1
    assert score([_problem("critical")]) == 92
    assert points([_problem("critical", "tests/a.py")]) == 2
    assert points([_problem("medium")] * 100) == 40 and points([_problem("low")] * 100) == 10
    report = to_dict(audit(repo, as_of=TODAY))
    assert report["score"]["points"] == sum(p["cost"] for p in report["problems"])


def test_the_report_is_plain_json_and_names_every_service(repo):
    report = json.loads(json.dumps(to_dict(audit(repo, as_of=TODAY))))
    assert report["format"] == 1 and report["checked"][0] == "shutdown"
    openai, stripe = report["services"]
    assert (openai["service"], openai["version"]) == ("OpenAI", "0.28.1")
    assert openai["worst"] == "critical"
    assert openai["count"] == len(openai["places"]) and openai["used_for"] and openai["problems"]
    assert (stripe["declared"], stripe["worst"], stripe["next"]) == ("stripe>=7", "", "")
    dates = [d["date"] for d in report["deadlines"]]
    assert dates == sorted(dates) and dates
    assert report["read"]["files"] == 3 and report["read"]["unread"] == []


def test_what_deprecify_toml_skips_and_ignores(repo):
    (repo / "deprecify.toml").write_text(
        'skip = ["tests"]\n\n[[ignore]]\nproblem = "shutdown:openai-models-2025-06-06"\n'
        'reason = "an old demo"\nuntil = 2027-01-01\n',
        encoding="utf-8",
    )
    found = audit(repo, as_of=TODAY)
    ids = {p.id for p in found.problems}
    assert "shutdown:openai-models-2024-09-13" not in ids  # only in tests, which are skipped
    assert [(p.id, i.reason) for p, i in found.ignored] == [
        ("shutdown:openai-models-2025-06-06", "an old demo")
    ]
    later = audit(repo, as_of=date(2027, 1, 1))
    assert not later.ignored, "it's back on the day it was ignored until"
    (repo / "deprecify.toml").write_text("skip = 3\n", encoding="utf-8")
    broken = to_dict(audit(repo, as_of=TODAY))
    assert "deprecify.toml isn't used" in broken["read"]["unread"][0]


def test_an_ignored_problem_is_back_when_it_changes():
    problem = _problem()
    item = Ignore(problem.id, unless=problem.state())
    assert item.covers(problem, TODAY)
    moved = _problem(places=[Place("app.py", 9)])
    assert item.covers(moved, TODAY), "code added above it isn't a change"
    assert not item.covers(_problem(places=[Place("app.py", 1), Place("b.py", 1)]), TODAY)
    assert not Ignore(problem.id, until=TODAY).covers(problem, TODAY)


def test_editing_deprecify_toml_keeps_what_people_wrote(tmp_path):
    before = (
        "# ours\nskip = [\n  'old',  # why\n]\n\n[[ignore]]\nproblem   = \"a\"\nreason='x'\n"
        '\n# keep me\n[[ignore]]\nproblem = "b"\n\n[other]\nkey = 1\n'
    )
    (tmp_path / "deprecify.toml").write_text(before, encoding="utf-8")
    choices = read(tmp_path)
    assert (choices.skip, [i.problem for i in choices.ignore]) == (["old"], ["a", "b"])
    choices.skip = ["old", 'we"ird\\']
    save(tmp_path, choices, lambda text: with_skip(text, choices.skip))
    choices.ignore = choices.ignore[1:]
    save(tmp_path, choices, lambda text: without_ignore(text, "a"))
    item = Ignore("c", 'say "hi"\nand [[ignore]]', TODAY, "", "Title = 1")
    choices.ignore.append(item)
    save(tmp_path, choices, lambda text: with_ignore(text, item))
    after = (tmp_path / "deprecify.toml").read_text(encoding="utf-8")
    assert "# ours" in after and "# keep me" in after and "[other]\nkey = 1" in after
    again = parse(after)
    assert again.skip == ["old", 'we"ird\\'] and [i.problem for i in again.ignore] == ["b", "c"]


def test_a_layout_that_cannot_be_edited_is_left_alone(tmp_path):
    odd = 'ignore = [{ problem = "a" }]\n'
    (tmp_path / "deprecify.toml").write_text(odd, encoding="utf-8")
    choices = read(tmp_path)
    choices.ignore = []
    with pytest.raises(ValueError, match="by hand"):
        save(tmp_path, choices, lambda text: without_ignore(text, "a"))
    assert (tmp_path / "deprecify.toml").read_text(encoding="utf-8") == odd


def test_one_saved_entry_a_day_and_what_changed_between_them(repo):
    audit(repo, as_of=date(2026, 12, 20))
    audit(repo, as_of=TODAY)
    (repo / "app.py").write_text("import openai\nopenai.Model.list()\n", encoding="utf-8")
    days = audit(repo, as_of=TODAY).days
    assert [d["date"] for d in days] == ["2026-12-20", "2026-12-25"]
    first, last = changes(days)
    assert first["new_count"] == 0 and first["gone_count"] == 0
    assert "shutdown:openai-models-2025-06-06" in {p["id"] for p in last["gone"]}
    assert last["score"] > first["score"] and "problems" not in last
    assert audit(repo, as_of=TODAY, remember=False).days == days
    saved.path_for(repo).write_text("{broken", encoding="utf-8")
    assert saved.load(repo) == []


def test_a_scan_works_where_nothing_can_be_saved(repo, monkeypatch):
    def refuse(path, body):
        raise PermissionError("read-only")

    monkeypatch.setattr(saved, "write_whole", refuse)
    assert audit(repo, as_of=TODAY).problems


def test_the_repository_is_described_without_running_git(tmp_path):
    assert describe(tmp_path) == {"name": tmp_path.name, "branch": "", "commit": "", "url": ""}
    git = tmp_path / ".git"
    git.mkdir()
    (git / "HEAD").write_text("ref: refs/heads/feat/new\n", encoding="utf-8")
    (git / "packed-refs").write_text(
        f"# pack-refs\n{'a' * 40} refs/heads/feat/new\n", encoding="utf-8"
    )
    (git / "config").write_text(
        '[core]\n\tbare = false\n[remote "origin"]\n\turl = https://me:key@github.com/o/n.git\n',
        encoding="utf-8",
    )
    assert describe(tmp_path) == {
        "name": "n", "branch": "feat/new", "commit": "a" * 40, "url": "https://github.com/o/n",
    }  # fmt: skip
    assert web_address("git@github.com:o/n.git") == "https://github.com/o/n"
    assert web_address("/srv/git/n") == ""


def test_parts_of_a_repository():
    named = {"src/app.py": "code", "tests/a.py": "tests", "web/a.spec.ts": "tests",
             "docs/a.md": "docs", "examples/a.py": "examples"}  # fmt: skip
    assert {file: part(file) for file in named} == named
