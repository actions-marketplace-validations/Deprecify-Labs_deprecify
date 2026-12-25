"""Known security problems of a repository, from its lockfiles to the score."""

import json
from datetime import date

import pytest
from typer.testing import CliRunner

from deprecify.audit import audit, saved, to_dict
from deprecify.audit.history import changes
from deprecify.cli import app
from tests.conftest import known

runner = CliRunner()
UV = """[[package]]
name = "shop"
source = {{ editable = "." }}
dependencies = [{{ name = "web-kit" }}]
[[package]]
name = "web-kit"
version = "{version}"
source = {{ registry = "https://pypi.org/simple" }}
dependencies = [{{ name = "parser" }}]
[[package]]
name = "parser"
version = "0.3"
source = {{ registry = "{registry}" }}
"""
PYPI = "https://pypi.org/simple"


@pytest.fixture
def shop(tmp_path):
    def make(version="1.2.0", registry=PYPI, code="import web_kit\n"):
        text = UV.format(version=version, registry=registry)
        (tmp_path / "uv.lock").write_text(text, encoding="utf-8")
        (tmp_path / "app.py").write_text(code, encoding="utf-8")
        return tmp_path

    return make


def one(root, **options):
    [problem] = audit(root, **options).problems
    return problem


def test_a_weak_package_that_the_code_imports(shop, security_list):
    row = known("web-kit", ranges=[("0", "1.2.4", "")], cve="CVE-2026-7", title="It leaks")
    security_list(pypi={"known": {"web-kit": [row]}})
    problem = one(shop())
    assert (problem.id, problem.severity) == ("security:pypi:web-kit", "high")
    assert (problem.title, problem.part, problem.when) == ("It leaks", "code", "Fix ready")
    assert problem.why == "Known as CVE-2026-7, rated high, public since 2026-01-02."
    assert problem.fix == "Upgrade web-kit to 1.2.4 or later."
    assert problem.breaks == 0 and "small step" in problem.effect
    assert [(p.file, p.line) for p in problem.places] == [("app.py", 1), ("uv.lock", 6)]
    assert problem.details["Used in your code"] == "1 file imports it"
    assert problem.source == "https://osv.dev/vulnerability/GHSA-1111"


def test_a_big_step_is_unknown_never_safe(shop, security_list):
    security_list(pypi={"known": {"web-kit": [known("web-kit", ranges=[("0", "3.0", "")])]}})
    problem = one(shop())
    assert problem.breakable and problem.breaks is None and "big step" in problem.effect


def test_a_package_that_another_one_brings_in_counts_for_a_quarter(shop, security_list):
    security_list(pypi={"known": {"parser": [known("parser", ranges=[("0", "0.4", "")])]}})
    found = audit(shop())
    [problem] = found.problems
    assert problem.part == "inside" and problem.details["Brought in by"] == "web-kit"
    assert problem.details["Used in your code"] == "No import found"
    assert to_dict(found)["score"]["points"] == 1.0  # 4 for high, a quarter of it


def test_several_problems_one_upgrade_and_what_stays_open(shop, security_list):
    rows = [known("web-kit", "medium", [("0", "1.3", "")], id="GHSA-a"),
            known("web-kit", "critical", [("0", "1.5", "")], id="GHSA-b", title="Runs code"),
            known("web-kit", "low", [("0", "", "")], id="GHSA-c")]  # fmt: skip
    security_list(pypi={"known": {"web-kit": rows}})
    problem = one(shop())
    assert problem.title == "3 known security problems in web-kit"
    assert problem.why == "The most serious: Runs code (rated critical)."
    assert problem.severity == "critical" and problem.when == "Partly fixable"
    assert problem.fix == "Upgrade web-kit to 1.5 or later. No version fixes GHSA-c yet."
    assert [n["id"] for n in problem.notices] == ["GHSA-b", "GHSA-a", "GHSA-c"]


def test_a_harmful_package_is_critical_wherever_it_is(shop, security_list):
    security_list(pypi={"harmful": {"parser": ["2026-5", [], []]}})
    problem = one(shop())
    assert problem.title == "parser is a harmful package" and problem.severity == "critical"
    assert problem.part == "code" and problem.fix == "Remove it now."
    assert problem.source == "https://osv.dev/vulnerability/MAL-2026-5"


def test_a_private_package_with_a_harmful_public_name_is_left_alone(shop, security_list):
    """Somebody can publish a harmful package under a company's private name."""
    security_list(pypi={"harmful": {"parser": ["2026-5", [], []], "shop": ["2026-6", [], []]}})
    assert audit(shop(registry="https://packages.example.com/simple")).problems == []


def test_removed_lines_and_the_upgrade_are_put_together(tmp_path, security_list):
    security_list(pypi={"known": {"openai": [known("openai", ranges=[("0", "1.2.0", "")])]}})
    (tmp_path / "requirements.txt").write_text("openai==0.28.1\n", encoding="utf-8")
    code = 'import openai\nopenai.ChatCompletion.create(model="x")\n'
    (tmp_path / "app.py").write_text(code, encoding="utf-8")
    problem = next(p for p in audit(tmp_path).problems if p.kind == "security")
    assert problem.breaks == 1 and problem.recipes == ["openai-python-v1"]


def test_without_a_list_nothing_is_said_to_be_checked(shop):
    found = audit(shop())
    report = to_dict(found)
    assert found.checked == ("shutdown", "code") and report["read"]["security"]["made"] == ""
    assert "couldn't be downloaded" in report["read"]["security"]["note"]


def test_the_download_can_be_turned_off(shop, security_list, monkeypatch):
    security_list(pypi={"known": {"web-kit": [known("web-kit")]}})
    from deprecify import settings

    settings.save(settings.Settings(security_list=False))
    found = audit(shop())
    assert found.security.made is None and "turned off" in found.security.note


def test_a_new_notice_about_the_same_package_shows_in_history(shop, security_list):
    root, first, second = shop(), date(2026, 12, 1), date(2026, 12, 2)
    row = known("web-kit", ranges=[("0", "1.2.4", "")])
    audit(root, as_of=date(2026, 11, 30))  # no list yet: only shutdowns were looked for
    security_list(pypi={"known": {"web-kit": [row]}})
    audit(root, as_of=first)
    before = changes(saved.load(root))
    assert before[-1]["started"] == ["security"] and before[-1]["new_count"] == 0

    from deprecify.advisories import download

    for file in download.folder().iterdir():
        file.unlink()  # tomorrow: a new list
    security_list(pypi={"known": {"web-kit": [row, known("web-kit", id="GHSA-2222")]}})
    audit(root, as_of=second)
    now = changes(saved.load(root))[-1]
    assert [p["title"] for p in now["new"]] == ["web-kit has a new known problem"]
    assert now["gone_count"] == 0 and now["started"] == []


def test_the_audit_command(shop, security_list, tmp_path_factory):
    security_list(pypi={"known": {"web-kit": [known("web-kit", "medium", title="It leaks")]}})
    root, out = str(shop()), tmp_path_factory.mktemp("out")
    said = runner.invoke(app, ["audit", root])
    assert said.exit_code == 0
    assert "Health score: 98 of 100." in said.output and "MEDIUM (1)" in said.output
    assert "△ It leaks" in said.output and "app.py:1  import web-kit" in said.output

    for level, code in (("medium", 1), ("low", 1), ("high", 0), ("critical", 0)):
        assert runner.invoke(app, ["audit", root, "--fail-on", level]).exit_code == code
    assert runner.invoke(app, ["audit", root, "--fail-on", "huge"]).exit_code == 2
    assert runner.invoke(app, ["audit", str(out / "missing")]).exit_code == 2

    report = json.loads(runner.invoke(app, ["audit", root, "--json"]).output)
    assert report["problems"][0]["id"] == "security:pypi:web-kit"
    assert report["read"]["security"]["entries"] == 1

    runner.invoke(app, ["audit", root, "-f", "sarif", "-o", str(out / "a.sarif")])
    [run] = json.loads((out / "a.sarif").read_text(encoding="utf-8"))["runs"]
    [rule] = run["tool"]["driver"]["rules"]
    assert rule["properties"]["security-severity"] == "5.5"
    places = [r["locations"][0]["physicalLocation"] for r in run["results"]]
    assert [p["artifactLocation"]["uri"] for p in places] == ["app.py", "uv.lock"]


def test_offline_downloads_nothing(shop, security_list, monkeypatch):
    security_list(pypi={"known": {"web-kit": [known("web-kit")]}})
    from deprecify.advisories import download

    monkeypatch.setattr(download, "fetch", lambda *_: pytest.fail("nothing is downloaded"))
    said = runner.invoke(app, ["audit", str(shop()), "--offline"])
    assert said.exit_code == 0 and "Security problems weren't checked." in said.output
    audit(shop(), offline=True)


def test_check_and_scan_never_touch_the_security_list(shop, monkeypatch):
    from deprecify.advisories import download

    monkeypatch.setattr(download, "fetch", lambda *_: pytest.fail("nothing is downloaded"))
    for command in ("scan", "check"):
        assert runner.invoke(app, [command, str(shop())]).exit_code == 0
