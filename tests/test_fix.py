"""Fix it: the change is made on a copy of the last commit, what the tests say decides the words,
and saving it can't touch the files, the branch or the staged work of whoever uses it."""

import subprocess
import tempfile
from pathlib import Path

import pytest

from deprecify.audit import audit
from deprecify.audit.problem import Place, Problem
from deprecify.fix import GitError, Job, save, testing, words
from deprecify.fix.diff import rows
from deprecify.fix.snapshot import take
from deprecify.fix.tested import NO_DOCKER, NO_TESTS
from deprecify.fix.tested import Tested as Verdict
from deprecify.migrate import FileChange
from deprecify.verify.installed import installed
from deprecify.verify.runner import Run
from tests.conftest import known

APP = """import openai
import web_kit

MODEL = "gpt-4-32k"


def ask():
    return web_kit.ask(MODEL)
"""
FILES = {
    "app.py": APP,
    "requirements.txt": "web-kit==1.2.0\nother==1\n",
    "run.sh": "#!/bin/sh\npython app.py\n",
    ".env": "KEY=made-up\n",
    ".env.example": "KEY=\n",
}


def git(root: Path, *args: str) -> str:
    who = ("-c", "user.name=Test", "-c", "user.email=test@example.com")
    done = subprocess.run(["git", *who, *args], cwd=root, capture_output=True, text=True,
                          check=True, encoding="utf-8")  # fmt: skip
    return done.stdout.strip("\n")


@pytest.fixture
def repo(tmp_path, monkeypatch, security_list):
    """A repository with a weak package and a retired model, committed."""
    for name in ("GIT_AUTHOR", "GIT_COMMITTER"):  # commits need a name on a bare computer too
        monkeypatch.setenv(f"{name}_NAME", "Test")
        monkeypatch.setenv(f"{name}_EMAIL", "test@example.com")
    security_list(pypi={"known": {"web-kit": [known("web-kit", ranges=[("0", "1.2.4", "")])]}})
    root = tmp_path / "shop"
    for name, text in FILES.items():
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        (root / name).write_text(text, encoding="utf-8")
    (root / "run.sh").chmod(0o755)
    git(root, "init", "-q", "-b", "main")
    git(root, "add", "-A")
    git(root, "update-index", "--chmod=+x", "run.sh")
    git(root, "commit", "-qm", "Start")
    return root


def job(root: Path, *ids: str, picked=None, sandbox=None) -> Job:
    problems = [p for p in audit(root, remember=False).found if p.id in ids]
    assert len(problems) == len(ids), [p.id for p in audit(root, remember=False).found]
    made = Job(root, problems, picked or {}, (), lambda: sandbox)
    made.run()
    return made


WEAK, MODEL = "security:pypi:web-kit", "shutdown:openai-models-2025-06-06"


def test_unsaved_work_stays_out_of_the_fix_and_safe(repo):
    (repo / "app.py").write_text(APP + "\n# not finished\n", encoding="utf-8")
    (repo / "new.py").write_text("import web_kit\n", encoding="utf-8")
    (repo / "run.sh").write_text("#!/bin/sh\necho staged\n", encoding="utf-8")
    git(repo, "add", "run.sh")
    before, files = (
        git(repo, "status", "--porcelain"),
        {p.name: p.read_bytes() for p in repo.iterdir() if p.is_file()},
    )
    done = job(repo, WEAK, MODEL)
    assert done.state == "ready" and sorted(done.at.unsaved) == ["app.py", "new.py", "run.sh"]
    done.save()
    branch = done.saved["branch"]
    assert git(repo, "status", "--porcelain") == before
    assert {p.name: p.read_bytes() for p in repo.iterdir() if p.is_file()} == files
    assert git(repo, "branch", "--show-current") == "main"
    changed = git(repo, "diff", "--name-only", "main", branch).splitlines()
    assert changed == ["app.py", "requirements.txt"]
    app = git(repo, "show", f"{branch}:app.py")
    assert "gpt-4-32k" not in app and "not finished" not in app
    assert "web-kit==1.2.4\nother==1" in git(repo, "show", f"{branch}:requirements.txt")
    assert git(repo, "log", "--format=%s", f"main..{branch}") == "Fix 2 problems found by Deprecify"


def test_the_copy_has_no_secrets_and_leaves_nothing_behind(repo):
    copy = take(repo, repo.parent / "copy")
    assert sorted(p.name for p in copy.tree.iterdir()) == [
        ".env.example",
        "app.py",
        "requirements.txt",
        "run.sh",
    ]
    assert not list(repo.parent.glob("*.index"))
    done = job(repo, WEAK)
    folder = done.at.tree.parent
    done.discard()
    assert not folder.exists()


def test_saving_twice_makes_a_second_branch(repo):
    first, second = job(repo, WEAK), job(repo, WEAK)
    first.save()
    second.save()
    assert first.saved["branch"] == "deprecify/upgrade-web-kit-to-1-2-4"
    assert second.saved["branch"] == "deprecify/upgrade-web-kit-to-1-2-4-2"


def test_saving_runs_no_hook_and_keeps_file_modes(repo):
    hook = repo / ".git" / "hooks" / "reference-transaction"
    hook.write_text("#!/bin/sh\necho ran >> hook-ran\n", encoding="utf-8")
    hook.chmod(0o755)
    at = take(repo, repo.parent / "copy")
    old = (at.tree / "run.sh").read_text(encoding="utf-8")
    (at.tree / "run.sh").write_text(old + "echo\n", encoding="utf-8")
    save.to_branch(
        at, [FileChange("run.sh", old, old + "echo\n", [])], "Say more\n", "deprecify/more"
    )
    assert git(repo, "ls-tree", "deprecify/more", "run.sh").startswith("100755")
    assert not (repo / "hook-ran").exists()


def test_a_project_in_a_folder_of_its_repository(repo):
    inside = repo / "services" / "bot"
    inside.mkdir(parents=True)
    (inside / "requirements.txt").write_text("web-kit==1.2.0\n", encoding="utf-8")
    git(repo, "add", "-A")
    git(repo, "commit", "-qm", "A service")
    done = job(inside, WEAK)
    assert [c.file for c in done.made.report.changes] == ["requirements.txt"]
    done.save()
    changed = git(repo, "diff", "--name-only", "main", done.saved["branch"])
    assert changed == "services/bot/requirements.txt"


def test_a_sparse_checkout_downloads_nothing(repo):
    (repo / "big").mkdir()
    (repo / "big" / "file.txt").write_text("a", encoding="utf-8")
    git(repo, "add", "-A")
    git(repo, "commit", "-qm", "A big folder")
    git(repo, "sparse-checkout", "set", "--no-cone", "/*", "!/big/")
    assert not (repo / "big").exists()
    copy = take(repo, repo.parent / "copy")
    assert not (copy.tree / "big").exists() and (copy.tree / "app.py").exists()
    done = job(repo, WEAK)
    done.save()
    assert git(repo, "diff", "--name-only", "main", done.saved["branch"]) == "requirements.txt"


def test_without_git_the_change_is_a_patch(tmp_path, security_list):
    security_list(pypi={"known": {"web-kit": [known("web-kit", ranges=[("0", "1.2.4", "")])]}})
    for name, text in FILES.items():
        (tmp_path / name).write_bytes(text.replace("\n", "\r\n").encode())
    done = job(tmp_path, WEAK)
    assert done.at.commit == ""
    with pytest.raises(GitError, match="no Git commit"):
        done.save()
    (tmp_path / "fix.patch").write_bytes(done.patch().encode())
    subprocess.run(["git", "apply", "fix.patch"], cwd=tmp_path, check=True)
    assert (tmp_path / "requirements.txt").read_bytes() == b"web-kit==1.2.4\r\nother==1\r\n"


def test_a_manifest_in_an_old_encoding_is_left_alone(repo):
    """Its letters can't be read, so writing it back would spoil them."""
    (repo / "requirements.txt").write_bytes(b"web-kit==1.2.0  # na\xefve\n")
    git(repo, "commit", "-qam", "Latin-1")
    assert job(repo, WEAK).state == "nothing"


def test_a_problem_in_unsaved_work_asks_for_a_commit_first(repo):
    (repo / "more.py").write_text('import openai\n\nMODEL = "gpt-4.5-preview"\n', encoding="utf-8")
    done = job(repo, "shutdown:openai-models-2025-07-14")
    assert done.state == "nothing" and "Commit your work first" in done.error


def test_the_model_a_person_picked_and_no_other(repo):
    (repo / "app.py").write_text('import openai\n\nMODEL = "gpt-4-0314"\n', encoding="utf-8")
    git(repo, "commit", "-qam", "Another model")
    id = "shutdown:openai-models-2026-03-26"
    [problem] = [p for p in audit(repo, remember=False).found if p.id == id]
    choice = problem.options["gpt-4-0314"][-1]
    assert problem.fixable and len(problem.options["gpt-4-0314"]) > 1
    done = job(repo, id, picked={"gpt-4-0314": choice})
    assert f'MODEL = "{choice}"' in done.made.report.changes[0].after
    assert words.title(done.solved(), done.picked) == f"Replace gpt-4-0314 with {choice}"
    assert job(repo, id, picked={"gpt-4-0314": 'x"; import os #'}).state == "nothing"


# ---- What the tests say ------------------------------------------------------------------


CHANGE = [FileChange("app.py", "a = 1\n", "a = 2\n", ["model-ids"])]


@pytest.fixture
def runs(monkeypatch, tmp_path):
    """runs(before, after): what checking a change says, for two test runs with these results."""
    (tmp_path / "tree" / "tests").mkdir(parents=True)
    (tmp_path / "tree" / "app.py").write_text("a = 1\n", encoding="utf-8")
    (tmp_path / "tree" / "tests" / "test_app.py").write_text(
        "def test_a(): pass\n", encoding="utf-8"
    )

    class Box:
        cache = "/cache"

    def check(before: Run, after: Run, change=CHANGE) -> Verdict:
        left = iter([before, after])
        monkeypatch.setattr(testing, "run", lambda *_: next(left))
        work = Path(tempfile.mkdtemp(prefix="work", dir=tmp_path))
        return testing.check(tmp_path / "tree", [], change, Box(), work, lambda _: None)

    return check


GREEN = Run({"t::a": "passed"}, {"app.py": {1}})


def test_tests_that_pass_with_the_change(runs):
    told = runs(GREEN, GREEN)
    assert (told.state, told.before, told.after) == ("passed", "1 passed", "1 passed")


def test_tests_for_another_language_say_nothing(runs):
    web = FileChange("web/package.json", '{"a": 1}', '{"a": 2}', ["upgrade"])
    told = runs(GREEN, GREEN, [web])
    assert (told.state, told.before) == ("not tested", "")
    assert told.why.startswith("Your tests run with pytest, and this change is in another")
    both = runs(GREEN, GREEN, [*CHANGE, web])
    assert (
        both.state == "passed" and "No test runs all of the change in web/package.json" in both.why
    )


def test_a_package_that_the_tests_ran_without(tmp_path):
    assert installed(tmp_path, "pypi", "requests") == ""  # nothing is installed: it can't tell
    (tmp_path / ".venv/lib/python3.12/site-packages/PyYAML-6.0.1.dist-info").mkdir(parents=True)
    (tmp_path / "node_modules/axios").mkdir(parents=True)
    (tmp_path / "node_modules/axios/package.json").write_text(
        '{"version": "1.6.7"}', encoding="utf-8"
    )
    assert installed(tmp_path, "pypi", "pyyaml") == "6.0.1"
    assert installed(tmp_path, "npm", "axios") == "1.6.7"
    assert installed(tmp_path, "pypi", "requests") is installed(tmp_path, "npm", "vite") is None


def test_a_broken_test_is_never_called_passed(runs):
    after = Run({"t::a": "failed", "t::b": "passed"}, {"app.py": {1}}, said="a is wrong")
    told = runs(Run({"t::a": "passed", "t::b": "passed"}), after)
    assert (told.state, told.broke, told.output) == ("broken", ["t::a"], "a is wrong")
    assert told.why == "One test that passed before fails now."
    assert "Fails now: `t::a`" in _description(told)


def test_a_test_that_disappears_is_not_a_pass(runs):
    told = runs(Run({"t::a": "passed", "t::b": "passed"}), GREEN)
    assert (told.state, told.broke) == ("broken", ["t::b"])
    assert told.why == "One test that passed before doesn't run any more."
    renamed = Run({"t::a": "passed", "t::b[gpt-6]": "passed"}, {"app.py": {1}})
    assert runs(Run({"t::a": "passed", "t::b[gpt-4]": "passed"}), renamed).state == "passed"


def test_tests_that_stop_running_mean_broken(runs):
    told = runs(GREEN, Run(error="installing the project failed:\nno such version"))
    assert (told.state, told.output) == ("broken", "no such version")
    assert "Not tested" not in words.tests(told)


def test_tests_that_never_ran_prove_nothing(runs):
    told = runs(Run(error="installing the project failed:\nx"), GREEN)
    assert told.state == "not tested" and "without the change either" in told.why


def test_failures_from_before_are_not_blamed_on_the_change(runs):
    red = Run({"t::a": "passed", "t::old": "failed"}, {"app.py": {1}})
    assert runs(red, red).state == "passed"


def test_no_passing_test_is_not_tested(runs):
    red = Run({"t::a": "failed"})
    assert runs(red, red).state == "not tested"


def test_without_docker_or_tests_it_says_so(repo):
    assert job(repo, WEAK).tested.why == NO_DOCKER

    class Box:
        cache = "/cache"

    assert job(repo, WEAK, sandbox=Box()).tested.why == NO_TESTS


# ---- The words and the red and green lines ------------------------------------------------


def _description(tested: Verdict) -> str:
    from deprecify.fix.make import Made
    from deprecify.migrate import MigrationReport

    problem = Problem("shutdown:x", "shutdown", "high", "It goes", "OpenAI", "It stops.",
                      places=[Place("app.py", 1)])  # fmt: skip
    return words.description([problem], Made(MigrationReport(".", [], CHANGE)), tested)


def test_the_description_says_what_was_not_tested():
    text = _description(Verdict(why=NO_DOCKER))
    assert "- `app.py`: +1 -1" in text and "Not tested. Your tests only run in a container" in text
    assert "safe" not in text.lower()


def test_lines_around_a_settings_file_are_not_shown():
    before = "A=1\nPASSWORD=made-up\nMODEL=old\nTOKEN=made-up\n"
    shown = rows(FileChange(".env.example", before, before.replace("old", "new"), []))
    said = str(shown["blocks"])
    assert "MODEL=new" in said and "made-up" not in said
    code = rows(FileChange("a.py", before, before.replace("old", "new"), []))
    assert "TOKEN" in str(code["blocks"])


def test_a_very_long_change_is_cut_and_says_so():
    change = rows(FileChange("a.py", "", "x\n" * 9000, []))
    assert change["added"] == 9000 and change["more"] > 0
    assert sum(len(block) for block in change["blocks"]) + change["more"] == 9000
