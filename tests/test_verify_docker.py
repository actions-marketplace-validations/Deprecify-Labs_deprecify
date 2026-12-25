"""`--verify` for real: Docker, pinned images, pip installs, pytest and coverage, end to end.

Opt in with DEPRECIFY_DOCKER_TESTS=1 (and Docker running): it pulls an image and installs
packages, so it doesn't run on every pull request.

    DEPRECIFY_DOCKER_TESTS=1 uv run pytest tests/test_verify_docker.py
"""

import os
from pathlib import Path

import pytest

from deprecify.audit.problem import Place, Problem
from deprecify.fix import Job
from deprecify.migrate import migrate
from deprecify.verify import VERIFIED, Docker, verify

pytestmark = pytest.mark.skipif(
    not os.environ.get("DEPRECIFY_DOCKER_TESTS") or not Docker.available(),
    reason="set DEPRECIFY_DOCKER_TESTS=1, with Docker running",
)
APP = """import openai


def show(response):
    return response["choices"][0]["message"]["content"]


def ask(prompt):
    return show(openai.ChatCompletion.create(model="gpt-4o", messages=[]))
"""
TEST = """from unittest.mock import patch

import openai

import app


def test_ask():
    fake = openai.openai_object.OpenAIObject.construct_from(
        {"choices": [{"message": {"content": "hi"}}]}
    )
    with patch("openai.ChatCompletion.create", return_value=fake):
        assert app.ask("x") == "hi"
"""


def _repo(root: Path, app: str) -> Path:
    (root / "tests").mkdir(parents=True)
    (root / "app.py").write_text(app, encoding="utf-8")
    (root / "tests" / "test_app.py").write_text(TEST, encoding="utf-8")
    (root / "requirements.txt").write_text("openai==0.28.1\npytest\n", encoding="utf-8")
    return root


def test_a_migration_that_breaks_a_test_is_caught(tmp_path):
    """`show()` reads the response as a dict, which 1.x objects aren't: the recipe can't see
    that, but the project's test does, so nothing is kept."""
    sandbox = Docker(Path.home() / ".cache" / "deprecify" / "uv")
    result = verify(migrate(_repo(tmp_path, APP), ["openai-python-v1"]), sandbox)
    assert result.broken == {"openai-python-v1": {"tests.test_app::test_ask"}}
    assert result.kept.changes == [] and result.labels == []


def test_a_good_migration_is_verified(tmp_path):
    """Read on the call itself, the response is something the recipe can convert."""
    good = "import openai\n\n\ndef ask(prompt):\n" + (
        '    resp = openai.ChatCompletion.create(model="gpt-4o", messages=[])\n'
        '    return resp["choices"][0]["message"]["content"]\n'
    )
    sandbox = Docker(Path.home() / ".cache" / "deprecify" / "uv")
    result = verify(migrate(_repo(tmp_path, good), ["openai-python-v1"]), sandbox)
    assert not result.broken and result.after.outcomes == {"tests.test_app::test_ask": "passed"}
    assert [item.label for item in result.labels] == [VERIFIED, VERIFIED, VERIFIED]


@pytest.mark.parametrize("limit", ["1.2.4", "1.2.0"])
def test_fix_it_updates_the_lockfile_and_runs_the_tests(tmp_path, limit):
    """minimist 1.2.0 to 1.2.8, in a project whose test asks for a version up to `limit`."""
    files = {
        "package.json": '{"name": "shop", "version": "1.0.0", "scripts": {"test": "node --test"},\n'
                        ' "dependencies": {"minimist": "1.2.0"}}\n',
        "package-lock.json": """{"name": "shop", "version": "1.0.0", "lockfileVersion": 3,
          "packages": {"": {"name": "shop", "version": "1.0.0",
            "dependencies": {"minimist": "1.2.0"}},
          "node_modules/minimist": {"version": "1.2.0",
            "resolved": "https://registry.npmjs.org/minimist/-/minimist-1.2.0.tgz"}}}""",
        "index.js": 'exports.parse = (args) => require("minimist")(args);\n',
        "index.test.js": f"""const test = require("node:test"), assert = require("node:assert");
test("reads options", () => assert.equal(require("./index.js").parse(["--a", "1"]).a, 1));
test("version", () => {{
  const found = require("minimist/package.json").version;
  assert.ok(found === "1.2.0" || "{limit}" !== "1.2.0", found);
}});
""",
    }  # fmt: skip
    for name, text in files.items():
        (tmp_path / name).write_text(text, encoding="utf-8")
    weak = Problem("security:npm:minimist", "security", "critical", "t", "minimist", "why",
                   places=[Place("package-lock.json", 3)], upgrade={"1.2.0": "1.2.8"},
                   package={"ecosystem": "npm", "name": "minimist"})  # fmt: skip
    job = Job(tmp_path, [weak], {}, (), lambda: Docker(tmp_path.parent / "cache"))
    job.run()
    assert job.state == "ready", job.error
    changed = {change.file: change.after for change in job.made.report.changes}
    assert '"minimist": "1.2.8"' in changed["package.json"]
    assert "minimist-1.2.8.tgz" in changed["package-lock.json"]
    assert job.tested.before == "2 passed"
    assert job.tested.state == ("broken" if limit == "1.2.0" else "passed"), job.tested
    job.discard()
