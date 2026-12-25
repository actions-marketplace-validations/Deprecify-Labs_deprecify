"""The example project on the website: made up, but with the answers of the real program."""

import json
import re
from pathlib import Path

import pytest

from deprecify.audit.problem import Problem
from deprecify.ui.saved import read
from tools.example import make

ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture(scope="module")
def report() -> dict:
    return read(make.OUT)


def test_it_shows_every_kind_of_problem(report):
    assert {p["kind"] for p in report["problems"]} == {
        "shutdown", "security", "code", "outdated", "licence", "unused"}  # fmt: skip
    assert report["example"] and len(report["days"]) > 10


def test_everything_that_can_be_started_was_made_before(report):
    """The page can't make a fix by itself, so a button without a saved answer would do nothing."""
    fields = Problem.__dataclass_fields__
    problems = [Problem(**{k: v for k, v in p.items() if k in fields}) for p in report["problems"]]
    wanted = {" ".join(p.id for p in step) for step in make.steps(problems)}
    assert set(report["fixes"]) == wanted and len(wanted) > 15
    for ids, made in report["fixes"].items():
        assert made["state"] == "ready", ids
        assert made["files"] and made["save"]["branch"], ids
    assert {made["tests"]["state"] for made in report["fixes"].values()} >= {"passed", "not tested"}
    assert set(report["compared"]) == {p.id for p in problems if p.upgrade}


def test_nothing_of_this_computer_or_a_key_is_in_it():
    text = make.OUT.read_text(encoding="utf-8")
    assert not re.search(r"/(Users|home|private|tmp|var)/[\w.-]+", text)
    assert make.made_up_key()[:20] not in text and make.KEY not in text
    assert not re.search(r"sk_live_\w{4,}", text)


def test_the_project_is_whole():
    about = make.project()
    assert about["name"] == json.loads(make.OUT.read_text(encoding="utf-8"))["repo"]["name"]
    assert {"pyproject.toml", "web/package.json", "config.yaml"} <= set(about["files"])
    assert sum(make.KEY in text for text in about["files"].values()) == 1
