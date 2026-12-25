"""An audit in every form: one HTML file, Markdown, SARIF, a comparison with an earlier one, and
the answers that an AI assistant gets."""

import json
import re

import pytest
from typer.testing import CliRunner

from deprecify.assistants.audits import audit_repository, check_package
from deprecify.audit import audit, to_dict
from deprecify.audit.since import since
from deprecify.cli import app
from deprecify.output import audit_html, audit_markdown, audit_sarif
from deprecify.output.labels import unmentioned
from deprecify.ui.onefile import script
from tests.conftest import known

runner = CliRunner()
ASKS = 'import openai\n\nopenai.ChatCompletion.create(model="gpt-4-32k")\n'
OPEN = "import requests\n\nrequests.get(address, verify=False)\n"


@pytest.fixture
def repo(tmp_path):
    root = tmp_path / "shop"
    root.mkdir()
    (root / "app.py").write_text(ASKS, encoding="utf-8")
    (root / "requirements.txt").write_text("openai==0.28.1\nrequests==2.31.0\n", encoding="utf-8")
    return root


def run(*args):
    return runner.invoke(app, ["audit", "--offline", *map(str, args)])


def test_one_html_file_that_loads_nothing(repo):
    page = audit_html.render(audit(repo, remember=False, offline=True))
    report = re.search(r'<script id="saved-report" type="application/json">(.*?)</script>', page)
    told = json.loads(report[1])
    assert told["repo"]["name"] == "shop" and told["map"] == {"app.py": 4} and "code" not in told
    assert "default-src 'none'" in page and "script-src 'sha256-" in page
    assert not re.search(r"""(?:src|href)=["'](?!data:)|url\((?!"data:)|@import""", page)
    assert "ChatCompletion.create(model" not in page  # none of the project's code


def test_the_code_goes_in_only_when_asked(repo):
    page = audit_html.render(audit(repo, remember=False, offline=True), with_code=True)
    assert "openai.ChatCompletion.create(model=" in page


def test_text_in_a_report_cannot_end_the_script(repo):
    (repo / "app.py").write_text(
        ASKS.replace("gpt-4-32k", "gpt-4-32k</script><b>"), encoding="utf-8"
    )
    page = audit_html.render(audit(repo, remember=False, offline=True), with_code=True)
    assert "\\u003c/script>\\u003cb>" in page and "</script><b>" not in page


def test_the_joined_script_names_everything_once():
    names = re.match(r"let ([\w$, ]+);\n", script())[1].split(", ")
    assert len(names) == len(set(names)) > 50
    assert not re.search(r"^\s*(?:import|export)\b", script(), re.M)


def test_markdown_says_what_when_and_where(repo):
    text = audit_markdown.render(audit(repo, remember=False, offline=True))
    assert text.startswith("## Deprecify audit: ") and "| 🔴 critical |" in text
    assert "- `app.py:3` " in text and "**Source:** <https://" in text
    assert "> ⚠️ " in text  # it says that nobody was asked about the packages


def test_a_packages_name_in_a_comment_calls_nobody():
    assert unmentioned("Move @azure/openai to 2.0") == "Move <code>@azure/openai</code> to 2.0"
    assert unmentioned("ask me@example.com or `@x/y`") == "ask me@example.com or `@x/y`"


def test_what_is_new_and_what_is_gone(repo, tmp_path):
    before = tmp_path / "before.json"
    assert run(repo, "-o", before).exit_code == 0
    (repo / "app.py").write_text(OPEN, encoding="utf-8")
    now = run(repo, "--since", before, "--format", "markdown", "--fail-on", "medium")
    assert now.exit_code == 1 and "**1 new problem, " in now.output
    assert "Fixed: " in now.output and re.search(r"of 100 \(was \d+\)", now.output)
    assert run(repo, "--since", before, "--fail-on", "high").exit_code == 0  # the new one is medium
    assert "1 new" in run(repo, "--since", before).output


def test_a_kind_that_was_not_checked_before_is_not_new(repo):
    result = audit(repo, remember=False, offline=True)
    before = to_dict(result) | {"problems": [], "checked": ["security"]}
    assert not since(result.problems, before).new
    before["checked"] = ["shutdown"]
    assert len(since(result.problems, before).new) == len(result.problems)


def test_each_files_ending_says_its_format(repo, tmp_path):
    files = [tmp_path / f"out/report.{end}" for end in ("json", "sarif", "md", "html", "txt")]
    assert run(repo, *(a for file in files for a in ("-o", file))).exit_code == 0
    starts = [file.read_text(encoding="utf-8")[:12] for file in files]
    assert starts[0][0] == starts[1][0] == "{" and starts[2].startswith("## Deprecify")
    assert starts[3].startswith("<!DOCTYPE") and starts[4].startswith("Read 1 file")
    assert run(repo, "--since", repo / "app.py").exit_code == 2


def test_own_code_is_sorted_by_seriousness_in_code_scanning(repo):
    (repo / "app.py").write_text(OPEN, encoding="utf-8")
    [rule] = audit_sarif.to_dict(audit(repo, remember=False, offline=True))["runs"][0]["tool"][
        "driver"
    ]["rules"]
    assert rule["properties"]["security-severity"] == "5.5"
    assert "security" in rule["properties"]["tags"]


def test_an_assistant_gets_the_same_problems_as_the_terminal(repo):
    (repo / "app.py").write_text(ASKS + OPEN, encoding="utf-8")
    told, listed = audit_repository(str(repo), offline=True), json.loads(run(repo, "--json").output)
    assert [p["id"] for p in told["problems"]] == [p["id"] for p in listed["problems"]]
    assert told["score"] == listed["score"]["now"] and told["more_problems"] == 0
    only = audit_repository(str(repo), only="code", offline=True)["problems"]
    assert [p["kind"] for p in only] == ["code"] and only[0]["places"] == ["app.py:6 verify=False"]
    assert "only must be one of" in audit_repository(str(repo), only="everything")["error"]


def test_a_package_is_checked_before_it_is_added(tmp_path, registry, security_list):
    registry(
        pypi={"web-kit": {"1.2.0": {"licence": "AGPL-3.0-only"}, "2.0": {"licence": "MIT"}},
              "copycat": {"1.0": {"licence": "MIT"}}},
    )  # fmt: skip
    weak = known("web-kit", ranges=[("0", "1.2.4", "")], title="It leaks")
    security_list(pypi={"known": {"web-kit": [weak]}, "harmful": {"copycat": ["2026-1", [], []]}})
    old = check_package("pypi", "web-kit", "1.2.0", str(tmp_path))
    assert [p["title"] for p in old["security_problems"]] == ["It leaks"]
    assert (old["move_to"], old["newest"]) == ("1.2.4", "2.0") and not old["harmful"]
    assert (old["licence"], old["licence_result"]) == ("AGPL-3.0-only", "conflict")
    new = check_package("pypi", "Web_Kit", path=str(tmp_path))
    assert (new["version"], new["security_problems"], new["licence"]) == ("2.0", [], "MIT")
    assert check_package("pypi", "copycat", path=str(tmp_path))["harmful"]
    made_up = check_package("pypi", "web-kit-helper-pro", path=str(tmp_path))
    assert made_up["newest"] == "" and "no package with this name" in made_up["notes"][0]
