"""`deprecify migrate --verify`: the engine, labels, runs and sandboxes, with a fake sandbox.

The fake writes the JUnit XML and coverage JSON a real run leaves, from a "judge" that
looks at the copied code: which tests pass, and which lines each test ran. Nothing here
starts a container or runs the sample projects.
"""

import ast
import json
import subprocess
from pathlib import Path

import pytest

from deprecify import textfile
from deprecify.migrate import FileChange, MigrationReport, migrate
from deprecify.verify import BROKEN, REVIEW, VERIFIED, Docker, Local, project, results, verify
from deprecify.verify.lines import MODULE, changed_functions
from deprecify.verify.model import label, newly_failed
from deprecify.verify.python_tools import PythonTools
from deprecify.verify.runner import Run, copy, run
from deprecify.verify.sandbox import Result

PY312 = "ghcr.io/astral-sh/uv:0.11.26-python3.12-trixie-slim"

APP = """import openai


def ask(prompt):
    resp = openai.ChatCompletion.create(model="gpt-4o", messages=[])
    return resp["choices"][0]["message"]["content"]


def unused():
    return openai.Model.list()
"""
TEST = 'import app\n\n\ndef test_ask():\n    assert app.ask("x")\n'


def _repo(tmp_path: Path, app: str = APP, test: str = TEST) -> Path:
    for name, text in {"app.py": app, "tests/test_app.py": test,
                       "requirements.txt": "openai==0.28.1\npytest\n"}.items():  # fmt: skip
        (tmp_path / name).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / name).write_text(text, encoding="utf-8")
    return tmp_path


def _spans(text: str, skip: str) -> set[int]:
    """Lines inside functions whose name starts with `skip`: tests never run them."""
    out = set()
    for node in ast.walk(ast.parse(text)):
        if isinstance(node, ast.FunctionDef) and node.name.startswith(skip):
            out.update(range(node.lineno, (node.end_lineno or node.lineno) + 1))
    return out


def judge(tree: Path):
    """The tests fail when the code holds BREAK; every line but `unused*` functions runs."""
    app = (tree / "app.py").read_text(encoding="utf-8")
    outcome = "failed" if "BREAK" in app or "gpt-6-luna" in app else "passed"
    ran = [n for n in range(1, len(app.splitlines()) + 1) if n not in _spans(app, "unused")]
    return {"tests.test_app::test_ask": outcome}, {"app.py": ran}


class Fake:
    name = "a fake sandbox"

    def __init__(self, judge=judge, install=0):
        self.judge, self.install, self.calls = judge, install, []

    def run(self, work, script, *, network, timeout, image):
        self.calls.append((work.name, network, script))
        if network:
            return Result(self.install, "installed" if self.install == 0 else "no such package")
        outcomes, ran = self.judge(work)
        out = work / ".deprecify"
        cases = "".join(
            f'<testcase classname="{t.split("::")[0]}" name="{t.split("::")[1]}">'
            + ("<failure/>" if r == "failed" else "")
            + "</testcase>"
            for t, r in outcomes.items()
        )
        (out / "junit.xml").write_text(f"<testsuite>{cases}</testsuite>", encoding="utf-8")
        test = next(iter(outcomes)).replace("::", ".")
        files = {f: {"executed_lines": lines, "contexts": {str(n): [test] for n in lines}}
                 for f, lines in ran.items()}  # fmt: skip
        (out / "report.json").write_text(json.dumps({"files": files}), encoding="utf-8")
        return Result(0, "")


def test_a_good_migration_is_verified_where_tests_ran_it(tmp_path):
    report = migrate(_repo(tmp_path), ["openai-python-v1"])
    sandbox = Fake()
    result = verify(report, sandbox)
    labels = {item.file: item for item in result.labels}
    assert labels["app.py"].label == REVIEW and "unused" in labels["app.py"].reason
    assert labels["requirements.txt"].label == VERIFIED
    assert [c[0] for c in sandbox.calls] == ["before", "before", "after", "after"]
    assert all(network for name, network, _ in sandbox.calls[::2])  # installs: network on
    assert not any(network for name, network, _ in sandbox.calls[1::2])  # tests: off


def test_a_recipe_that_breaks_a_test_is_left_out(tmp_path):
    report = migrate(_repo(tmp_path))  # model-ids renames gpt-4o, which the judge rejects
    said = []
    result = verify(report, Fake(), say=said.append)
    assert set(result.broken) == {"model-ids"} and result.broken["model-ids"] == {
        "tests.test_app::test_ask"
    }
    assert all("openai-python-v1" in c.recipes and "model-ids" not in c.recipes
               for c in result.kept.changes)  # fmt: skip
    assert "gpt-6-luna" not in result.kept.changes[0].after
    assert any("model-ids on its own" in line for line in said)


def test_when_every_recipe_breaks_nothing_is_kept(tmp_path):
    def migrated_fails(tree):
        outcomes, ran = judge(tree)
        broken = "client.chat" in (tree / "app.py").read_text(encoding="utf-8")
        return {test: "failed" if broken else r for test, r in outcomes.items()}, ran

    report = migrate(_repo(tmp_path), ["openai-python-v1"])
    result = verify(report, Fake(migrated_fails))
    assert result.broken == {"openai-python-v1": {"tests.test_app::test_ask"}}
    assert result.kept.changes == [] and result.labels == []


def test_no_tests_or_tests_that_dont_run_are_reported(tmp_path):
    repo = _repo(tmp_path)
    (repo / "tests" / "test_app.py").unlink()
    (repo / "tests").rmdir()
    result = verify(migrate(repo, ["openai-python-v1"]), Fake(), propose=lambda kept: ([], []))
    assert {item.label for item in result.labels} == {REVIEW} and result.before is None
    assert "has none" in result.ai_notes[0]
    broken = verify(migrate(_repo(tmp_path / "b"), ["openai-python-v1"]), Fake(install=1))
    assert broken.error.startswith("the tests don't run before the migration: installing")
    assert {item.label for item in broken.labels} == {REVIEW}


def test_ai_fixes_are_kept_only_when_passing_tests_ran_them(tmp_path):
    repo = _repo(tmp_path, APP + "\n\ndef helper():\n    return 1\n")
    text = (repo / "app.py").read_text(encoding="utf-8")

    def fix(old: str, new: str) -> FileChange:
        return FileChange("app.py", text, text.replace(old, new), ["ai:test-entry"])

    good = fix("return 1", "return 2")
    breaks = fix("return 1", "return 'BREAK'")
    untested = fix("return openai.Model.list()", "return None")
    result = verify(MigrationReport(str(repo), []), Fake(),
                    propose=lambda kept: ([good, breaks, untested], ["one note"]))  # fmt: skip
    found = {item.reason: item.label for item in result.ai}
    assert list(found.values()) == [VERIFIED, BROKEN, REVIEW]
    assert result.ai_notes == ["one note"]
    assert [c.after for c in result.kept.changes] == [good.after]


def test_project_plans(tmp_path):
    assert project.plan(tmp_path) is None  # no tests
    (tmp_path / "tests").mkdir()
    (tmp_path / "tests" / "test_x.py").write_text("", encoding="utf-8")
    (tmp_path / "pyproject.toml").write_text(
        '[tool.poetry.dependencies]\npython = "^3.11"\n[project]\nname = "x"\n'
        '[project.optional-dependencies]\ntest = ["pytest"]\n'
        '[dependency-groups]\ndev = ["ruff"]\n',
        encoding="utf-8",
    )
    (tmp_path / "requirements-dev.txt").write_text("pytest\n", encoding="utf-8")
    found = project.plan(tmp_path)
    assert (found.python, found.groups) == ("3.11", ["dev"])
    assert found.install == ["-e .[test]", "-r requirements-dev.txt", "pytest coverage"]
    (tmp_path / ".python-version").write_text("3.13.1\n", encoding="utf-8")
    assert project.plan(tmp_path).python == "3.13"
    assert (
        project.python_for(tmp_path / "none", {"project": {"requires-python": ">=3.12"}}) == "3.12"
    )
    assert project.python_for(tmp_path / "none", {"project": {"requires-python": "junk"}}) == "3.12"


def test_an_app_that_is_no_package_is_not_built(tmp_path):
    """uv doesn't build a project without a build system, and a build of two folders fails."""
    (tmp_path / "tests").mkdir()
    (tmp_path / "tests" / "test_x.py").write_text("", encoding="utf-8")
    toml = tmp_path / "pyproject.toml"

    def install(text: str) -> str:
        toml.write_text(text, encoding="utf-8")
        return project.plan(tmp_path).install[0]

    app = '[project]\nname = "x"\n[project.optional-dependencies]\ntest = ["pytest"]\n'
    build = '[build-system]\nrequires = ["hatchling"]\n'
    assert install(app) == "-r pyproject.toml --extra test"
    assert install(app + build) == "-e .[test]"
    assert install(app + build + "[tool.uv]\npackage = false\n") == "-r pyproject.toml --extra test"
    assert install(app + "[tool.uv]\npackage = true\n") == "-e .[test]"
    (tmp_path / "src").mkdir()
    assert install(app) == "-e .[test]"


def test_results_count_only_lines_passing_tests_ran(tmp_path):
    junit = tmp_path / "junit.xml"
    junit.write_text('<testsuite><testcase classname="t" name="a"/><testcase classname="t" '
                     'name="b[1]"><failure/></testcase><testcase classname="t" name="c">'
                     "<skipped/></testcase></testsuite>", encoding="utf-8")  # fmt: skip
    found = results.outcomes(junit)
    assert found == {"t::a": "passed", "t::b[1]": "failed", "t::c": "skipped"}
    report = tmp_path / "report.json"
    report.write_text(json.dumps({"files": {"./app.py": {"executed_lines": [1, 2, 3, 4],
        "contexts": {"1": [""], "2": ["t.a"], "3": ["t.b"], "4": ["t.b", "t.a"]}},
        "lib.py": {"executed_lines": [7]}}}), encoding="utf-8")  # fmt: skip
    assert results.executed(report, found) == {"app.py": {1, 2, 4}, "lib.py": {7}}
    renamed = {"pkg.tests.test_app::test_x[2]": "passed", "pkg.tests.test_app::test_y": "failed"}
    report.write_text(json.dumps({"files": {"m.py": {"contexts": {
        "1": [""], "2": ["test_app.test_x"], "3": ["test_app.test_y"]}}}}),
        encoding="utf-8")  # fmt: skip
    assert results.executed(report, renamed) == {"m.py": {1, 2}}  # coverage's import names
    assert results.executed(report, {"t::a": "failed"}) == {"m.py": set()}  # none passed
    assert results.outcomes(tmp_path / "missing.xml") is None
    junit.write_text("<not xml", encoding="utf-8")
    assert results.outcomes(junit) is None and results.executed(tmp_path / "none.json") == {}


def test_changes_are_judged_function_by_function():
    before = "import a\n\n\ndef f():\n    return 1\n\n\ndef g():\n    return 1\n"
    after = (
        "import a\nclient = a.C()\n\n\ndef f():\n    return [\n        2,\n    ]\n\n\n"
        "def g():\n    return 1\n"
    )
    change = FileChange("m.py", before, after, ["r"])
    assert changed_functions(change) == {"f": {6}}  # the list's lines count as its first line
    only_top = FileChange("m.py", "import a\n", "import a\nclient = a.C()\n# note\n", ["r"])
    assert changed_functions(only_top) == {MODULE: {2}}
    ran = Run({"t::a": "passed"}, {"m.py": {6}})
    assert label(change, ran).label == VERIFIED
    assert label(change, Run({}, {"m.py": set()})).label == REVIEW
    assert newly_failed(Run({"t::a": "passed"}), Run(error="boom")) == {"(the tests no longer run)"}
    assert newly_failed(
        Run({"t::a": "failed", "t::b": "passed"}),
        Run({"t::a": "failed", "t::b": "failed", "t::c": "failed"}),
    ) == {"t::b"}


def test_the_copy_leaves_out_secrets_and_environments(tmp_path):
    repo = _repo(tmp_path / "repo")
    for name in (".env", ".env.local", ".env.example", ".git/config", ".venv/x", "node_modules/y"):
        (repo / name).parent.mkdir(parents=True, exist_ok=True)
        (repo / name).write_text("x", encoding="utf-8")
    tree = copy(repo, tmp_path / "copy", {"app.py": "changed\n", "new/file.py": "new\n"})
    names = {p.relative_to(tree).as_posix() for p in tree.rglob("*") if p.is_file()}
    assert ".env.example" in names and "new/file.py" in names
    assert not names & {".env", ".env.local", ".git/config", ".venv/x", "node_modules/y"}
    assert (tree / "app.py").read_text(encoding="utf-8") == "changed\n"


def test_a_run_reports_why_it_has_no_results(tmp_path):
    tree = _repo(tmp_path)
    plan = PythonTools(project.plan(tree))
    assert run(tree, plan, Fake(install=1), 60).error.startswith("installing the project failed")

    class NoReport(Fake):
        def run(self, work, script, *, network, timeout, image):
            return Result(0, "") if network else Result(2, "ImportError: boom")

    assert "pytest didn't run" in run(tree, plan, NoReport(), 60).error


def test_the_docker_sandbox_isolates_the_tests(tmp_path, monkeypatch):
    seen = []

    def fake(command, **kwargs):
        seen.append(command)
        return subprocess.CompletedProcess(command, 0, "out", "")

    monkeypatch.setattr(subprocess, "run", fake)
    docker = Docker(tmp_path / "cache")
    docker.run(tmp_path, "pytest", network=False, timeout=5, image=PY312)
    docker.run(tmp_path, "install", network=True, timeout=5, image=PY312)
    tests, install = seen
    for flag in ("--read-only", "--cap-drop", "no-new-privileges", "--rm"):
        assert flag in tests
    assert "none" in tests and "--network" in tests and "--network" not in install
    assert tests[-4:] == [PY312, "sh", "-c", "pytest"]
    assert (
        "npm_config_cache=/cache/npm" in tests
        and "MAVEN_OPTS=-Dmaven.repo.local=/cache/m2" in tests
    )
    assert not any(part.startswith(("OPENAI", "AWS")) for part in tests)


def test_timeouts_and_a_missing_docker(tmp_path, monkeypatch):
    killed = []

    def slow(command, **kwargs):
        if command[:2] == ["docker", "kill"]:
            killed.append(command)
            return subprocess.CompletedProcess(command, 0)
        raise subprocess.TimeoutExpired(command, 5)

    monkeypatch.setattr(subprocess, "run", slow)
    for sandbox in (Docker(tmp_path), Local(tmp_path)):
        done = sandbox.run(tmp_path, "x", network=False, timeout=5, image=PY312)
        assert done.code == 124 and "timed out after 5 s" in done.output
    assert killed
    monkeypatch.setattr("shutil.which", lambda name: None)
    assert Docker.available() is False


def test_the_local_sandbox_passes_on_no_secrets(tmp_path, monkeypatch):
    seen = {}

    def fake(command, **kwargs):
        seen.update(kwargs["env"])
        return subprocess.CompletedProcess(command, 0, "", "")

    monkeypatch.setenv("OPENAI_API_KEY", "sk-not-a-real-key")
    monkeypatch.setenv("PATH", "/usr/bin")
    monkeypatch.setattr(subprocess, "run", fake)
    Local(tmp_path / "cache").run(tmp_path, "pytest", network=False, timeout=5, image=PY312)
    assert seen["PATH"] == "/usr/bin" and "OPENAI_API_KEY" not in seen
    assert seen["UV_CACHE_DIR"] == str(tmp_path / "cache")


@pytest.mark.parametrize("args", [["--verify", "--sandbox", "docker"]])
def test_verify_needs_docker_or_a_choice(tmp_path, monkeypatch, args):
    from typer.testing import CliRunner

    from deprecify.cli import app

    monkeypatch.setattr(Docker, "available", staticmethod(lambda: False))
    result = CliRunner().invoke(app, ["migrate", str(_repo(tmp_path)), *args])
    assert result.exit_code == 2 and "--sandbox local" in result.output


def test_ai_fixes_that_break_tests_together_are_all_dropped(tmp_path):
    repo = _repo(tmp_path, APP + "\n\ndef helper():\n    return 1\n")
    (repo / "lib.py").write_text("def other():\n    return 1\n", encoding="utf-8")
    app_text, lib_text = (
        (repo / "app.py").read_text(encoding="utf-8"),
        (repo / "lib.py").read_text(encoding="utf-8"),
    )

    def together(tree):
        outcomes, ran = judge(tree)
        both = "FIX_A" in (tree / "app.py").read_text(encoding="utf-8") and "FIX_B" in (
            tree / "lib.py"
        ).read_text(encoding="utf-8")
        ran["lib.py"] = [1, 2]
        return {t: "failed" if both else r for t, r in outcomes.items()}, ran

    def propose(kept):  # built on the recipe's text, as the real proposer does
        app = next(c for c in kept.changes if c.file == "app.py")
        fix_a = FileChange("app.py", app_text, app.after.replace("return 1", "return 'FIX_A'"),
                           ["ai:a"])  # fmt: skip
        fix_b = FileChange("lib.py", lib_text, lib_text.replace("return 1", "return 'FIX_B'"),
                           ["ai:b"])  # fmt: skip
        return [fix_a, fix_b], []

    said = []
    result = verify(migrate(repo, ["openai-python-v1"]), Fake(together), say=said.append,
                    propose=propose)  # fmt: skip
    assert [item.label for item in result.ai] == [BROKEN, BROKEN]
    assert all("together" in item.reason for item in result.ai)
    assert "FIX_A" not in next(c.after for c in result.kept.changes if c.file == "app.py")
    assert "Testing the AI fixes together" in said


def test_an_ai_fix_joins_the_recipe_change_to_its_file(tmp_path):
    repo = _repo(tmp_path, APP + "\n\ndef helper():\n    return 1\n")
    report = migrate(repo, ["openai-python-v1"])

    def propose(kept):
        recipe = next(c for c in kept.changes if c.file == "app.py")
        after = recipe.after.replace("return 1", "return 2")
        return [FileChange("app.py", recipe.before, after, ["ai:x"])], []

    result = verify(report, Fake(), propose=propose)
    change = next(c for c in result.kept.changes if c.file == "app.py")
    assert change.recipes == ["openai-python-v1", "ai:x"] and "return 2" in change.after
    assert "client.chat.completions.create" in change.after  # the recipe's change stays
    assert change.before == textfile.read(repo / "app.py")  # as on disk: CRLF on Windows


def test_the_report_shows_the_migrated_run_and_what_was_kept(tmp_path):
    """ "after" is the run with every change; a second line is the run without the recipes
    that broke tests; and with nothing left, the report says so rather than "nothing to do"."""
    from deprecify.output import migrate_text, verify_text

    partly = verify(migrate(_repo(tmp_path / "a")), Fake())
    lines = verify_text.render(partly)
    assert "  after:  1 failed" in lines
    assert "  without the recipes that broke tests: 1 passed" in lines
    assert verify_text.to_dict(partly)["kept"]["outcomes"] == {"tests.test_app::test_ask": "passed"}

    def migrated_fails(tree):
        outcomes, ran = judge(tree)
        broken = "client.chat" in (tree / "app.py").read_text(encoding="utf-8")
        return {test: "failed" if broken else r for test, r in outcomes.items()}, ran

    none = verify(migrate(_repo(tmp_path / "b"), ["openai-python-v1"]), Fake(migrated_fails))
    lines = verify_text.render(none)
    assert "  after:  1 failed" in lines and not any("without the recipes" in x for x in lines)
    text = migrate_text.render(none.kept, extra=lines, after=verify_text.summary(none))
    assert text.startswith("Migrating ") and "with openai-python-v1" in text.splitlines()[0]
    assert text.rstrip().endswith("left out for breaking tests. Nothing is left to apply.")
