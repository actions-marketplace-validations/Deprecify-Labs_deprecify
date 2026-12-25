"""Phase 7: the MCP server's tools, setup for each assistant, PR descriptions, the Action."""

import base64
import json
import os
import re
import shutil
import subprocess
import sys
import tomllib
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import anyio
import pytest
from typer.testing import CliRunner

from deprecify.assistants import migrations, setup, tools
from deprecify.assistants.setup_files import write
from deprecify.cli import app
from deprecify.migrate import migrate
from deprecify.output.pr_text import render_pr

runner = CliRunner()
ROOT = Path(__file__).parent.parent


def _bash() -> str | None:
    """On Windows, plain `bash` is WSL's (often with no Linux installed), and the Action
    runs Git Bash: find it beside git, which lives in one of Git's folders (cmd, bin,
    mingw64/bin)."""
    if os.name != "nt":
        return shutil.which("bash")
    git = shutil.which("git")
    found = [d / "bin" / "bash.exe" for d in Path(git).resolve().parents] if git else []
    return next((str(b) for b in found if b.is_file()), None)


BASH = _bash()
APP = """import openai


def ask(prompt):
    resp = openai.ChatCompletion.create(model="gpt-4o", messages=[])
    return resp["choices"][0]["message"]["content"]
"""


def _repo(path: Path) -> Path:
    (path / "tests").mkdir(parents=True)
    (path / "app.py").write_text(APP, encoding="utf-8")
    (path / "tests" / "test_app.py").write_text(
        "import app\n\n\ndef test_ask():\n    app.ask\n", encoding="utf-8"
    )
    (path / "requirements.txt").write_text("openai==0.28.1\npytest\n", encoding="utf-8")
    return path


def test_is_retired_answers_for_models_symbols_and_urls():
    model = tools.is_retired("openai/gpt-4o")
    assert model["retired"] and model["model"] == "gpt-4o"
    assert model["found"][0]["replace_with"] == "gpt-6-luna" and model["found"][0]["source"]
    assert tools.is_retired("openai.ChatCompletion.create")["found"][0]["id"] == (
        "openai-python-v1-module-api"
    )
    assert tools.is_retired("https://api.openai.com/v1/assistants")["retired"]
    assert tools.is_retired("gpt-6-luna") == {
        "name": "gpt-6-luna",
        "retired": False,
        "found": [],
        "data_from": None,  # a copy run from the repository has no release date
    }


def test_check_code_lists_places_for_the_repo_or_one_file(tmp_path, monkeypatch):
    repo = _repo(tmp_path)
    (repo / "other.py").write_text(
        "import openai\n" + "openai.Model.list()\n" * 30, encoding="utf-8"
    )
    found = {f["id"]: f for f in tools.check_code(str(repo))["findings"]}
    module_api = found["openai-python-v1-module-api"]
    assert len(module_api["places"]) == tools.MAX_PLACES and module_api["more_places"] > 0
    only = tools.check_code(str(repo), "app.py")["findings"]
    assert all(place.startswith("app.py:") for f in only for place in f["places"])


def test_plan_writes_nothing_and_run_writes(tmp_path):
    repo = _repo(tmp_path)
    plan = migrations.plan(str(repo), ["openai-python-v1"])
    assert [c["file"] for c in plan["changes"]] == ["app.py", "requirements.txt"]
    assert plan["changes"][0]["diff"].startswith("--- a/app.py")
    assert (repo / "app.py").read_text(encoding="utf-8") == APP
    done = migrations.run(str(repo), ["openai-python-v1"])
    assert done["written"] == ["app.py", "requirements.txt"]
    assert "client.chat.completions.create" in (repo / "app.py").read_text(encoding="utf-8")
    assert {r["id"] for r in migrations.recipes()} >= {"openai-python-v1", "model-ids"}


def test_the_mcp_server_over_stdio(tmp_path):
    """The server as an assistant starts it: a subprocess, spoken to with the MCP client."""
    from mcp.client.session import ClientSession
    from mcp.client.stdio import StdioServerParameters, stdio_client

    repo = _repo(tmp_path)
    command = [sys.executable, "-c", "from deprecify.cli import app; app()", "mcp"]

    async def talk():
        params = StdioServerParameters(command=command[0], args=command[1:], cwd=str(repo))
        async with (
            stdio_client(params) as (read, write_stream),
            ClientSession(read, write_stream) as session,
        ):
            init = await session.initialize()
            listed = (await session.list_tools()).tools
            answer = await session.call_tool("is_retired", {"name": "gpt-4o"})
            found = await session.call_tool("check_code", {})
            return init, listed, answer, found

    init, listed, answer, found = anyio.run(talk)
    assert init.server_info.name == "deprecify" and "is_retired" in init.instructions
    hints = {t.name: t.annotations.read_only_hint for t in listed}
    assert hints.pop("apply_migration") is False and all(hints.values())
    assert set(hints) == {"is_retired", "check_code", "audit_repository", "check_package",
                          "list_recipes", "plan_migration"}  # fmt: skip
    assert answer.structured_content["found"][0]["replace_with"] == "gpt-6-luna"
    assert found.structured_content["findings"]


def test_setup_for_each_assistant():
    text = {client: setup.instructions(client) for client in setup.CLIENTS}
    assert "claude mcp add --scope project deprecify -- uvx --from" in text["claude"]
    assert "codex mcp add deprecify -- uvx" in text["codex"]
    assert ".agents/mcp_config.json" in text["antigravity"]
    link = setup.cursor_link()
    query = parse_qs(urlsplit(link).query)
    assert link.startswith("cursor://anysphere.cursor-deeplink/mcp/install?name=deprecify")
    assert json.loads(base64.b64decode(query["config"][0])) == setup.SERVER
    table = tomllib.loads(setup.codex_table())["mcp_servers"]["deprecify"]
    assert table == setup.SERVER


def test_writing_setup_merges_and_never_breaks_files(tmp_path):
    (tmp_path / ".cursor").mkdir()
    (tmp_path / ".cursor" / "mcp.json").write_text(
        '{"mcpServers": {"other": {"command": "x"}}}', encoding="utf-8"
    )
    (tmp_path / "AGENTS.md").write_text("# Rules\n\nBe kind.\n", encoding="utf-8")
    (tmp_path / ".mcp.json").write_text("{broken", encoding="utf-8")
    assert write("cursor", tmp_path) == ([".cursor/mcp.json", ".cursor/rules/deprecify.mdc"], [])
    servers = json.loads((tmp_path / ".cursor" / "mcp.json").read_text(encoding="utf-8"))[
        "mcpServers"
    ]
    assert set(servers) == {"other", "deprecify"}
    assert (
        (tmp_path / ".cursor/rules/deprecify.mdc")
        .read_text(encoding="utf-8")
        .startswith("---\ndescription")
    )
    assert write("codex", tmp_path) == ([".codex/config.toml", "AGENTS.md"], [])
    assert "Be kind." in (tmp_path / "AGENTS.md").read_text(encoding="utf-8")
    assert write("codex", tmp_path) == ([], [])  # twice: nothing new
    assert write("claude", tmp_path) == (
        ["CLAUDE.md"],
        [".mcp.json: not valid JSON, so it was left alone"],
    )
    assert (tmp_path / ".mcp.json").read_text(encoding="utf-8") == "{broken"
    result = runner.invoke(app, ["assistants", "antigravity", "--write", "--path", str(tmp_path)])
    assert "wrote .agents/mcp_config.json" in result.output
    assert runner.invoke(app, ["assistants", "vim"]).exit_code == 2
    assert "Cursor" in runner.invoke(app, ["assistants"]).output


def test_mcp_without_its_extra_says_how_to_install(monkeypatch):
    for module in ("deprecify.assistants.server", "mcp"):
        monkeypatch.setitem(sys.modules, module, None)
    result = runner.invoke(app, ["mcp"])
    assert result.exit_code == 2 and "the MCP server needs the 'mcp' extra" in result.output
    assert '"deprecify[mcp]"' in result.output


def test_pull_request_descriptions(tmp_path):
    from deprecify.verify import VERIFIED, Label, Verification

    report = migrate(_repo(tmp_path), ["openai-python-v1"])
    plain = render_pr(report)
    assert plain.startswith("## openai 0.x to 1.x")
    assert "| Module-level API classes" in plain and "Engines" not in plain  # only what's used
    assert "Not verified here" in plain and "never merges" in plain
    label = Label("app.py", ["openai-python-v1"], VERIFIED, "passing tests ran it")
    checked = Verification("a container", report, [label])
    assert "✔ **verified** `app.py`" in render_pr(report, checked)
    checked.error = "the tests don't run"
    assert "Couldn't run the tests: the tests don't run" in render_pr(report, checked)


@pytest.mark.skipif(shutil.which("git") is None or shutil.which("uvx") is None or BASH is None,
                    reason="needs git, uv and bash")  # fmt: skip
def test_the_actions_scripts_end_to_end(tmp_path):
    """migrate.sh and check.sh, as the Action runs them, with a stand-in `gh`."""
    remote, work, temp, bin_dir = (
        tmp_path / name for name in ("remote.git", "work", "temp", "bin")
    )
    temp.mkdir()
    bin_dir.mkdir()
    subprocess.run(["git", "init", "-q", "--bare", "-b", "main", str(remote)], check=True)
    _repo(work)
    git = ["git", "-C", str(work), "-c", "user.name=t", "-c", "user.email=t@example.invalid"]
    steps = [
        ["init", "-q", "-b", "main"],
        ["add", "-A"],
        ["commit", "-qm", "init"],
        ["remote", "add", "origin", str(remote)],
        ["push", "-q", "origin", "main"],
    ]
    for args in steps:
        subprocess.run([*git, *args], check=True)
    log = tmp_path / "gh.log"
    (bin_dir / "gh").write_text(
        f'#!/bin/sh\necho "$*" >> "{log.as_posix()}"\ncase "$1 $2" in\n"repo view") echo main;;\n'
        '"pr create") echo https://github.com/example/app/pull/7;;\nesac\n',
        encoding="utf-8",
    )
    (bin_dir / "gh").chmod(0o755)
    env = {**os.environ, "PATH": f"{bin_dir}{os.pathsep}{os.environ['PATH']}",
           "UV_CACHE_DIR": str(tmp_path / "uv"),  # build this checkout, not a cached one
           "GITHUB_ACTION_PATH": str(ROOT), "GITHUB_WORKSPACE": str(work), "RUNNER_TEMP": str(temp),
           "GITHUB_OUTPUT": str(tmp_path / "out"), "GITHUB_STEP_SUMMARY": str(tmp_path / "summary"),
           "GITHUB_REPOSITORY": "example/app", "INPUT_PATH": ".",
           "INPUT_RECIPES": "openai-python-v1",
           "INPUT_VERIFY": "false", "INPUT_BASE": "", "INPUT_FAIL_ON": "overdue",
           "INPUT_COMMENT": "true", "PR_NUMBER": "5"}  # fmt: skip
    subprocess.run([BASH, str(ROOT / "action" / "migrate.sh")], cwd=work, env=env, check=True)
    branches = subprocess.run(
        ["git", "-C", str(remote), "branch"],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    assert "deprecify/openai-python-v1" in branches.stdout
    calls = log.read_text(encoding="utf-8")
    assert "pr create --base main --head deprecify/openai-python-v1" in calls
    assert "pull-requests=https://github.com/example/app/pull/7" in (tmp_path / "out").read_text(
        encoding="utf-8"
    )
    assert "### Why" in (temp / "pr-openai-python-v1.md").read_text(encoding="utf-8")
    subprocess.run([BASH, str(ROOT / "action" / "check.sh")], cwd=work, env=env, check=True)
    assert (temp / "deprecify-exit").read_text(
        encoding="utf-8"
    ).strip() == "1"  # something is overdue
    assert "findings=" in (tmp_path / "out").read_text(
        encoding="utf-8"
    ) and "pr comment 5" in log.read_text(encoding="utf-8")
    assert json.loads((temp / "deprecify.sarif").read_text(encoding="utf-8"))["runs"][0]["results"]

    # With `audit: true`, a pull request hears what it adds to the branch that it goes into.
    base = subprocess.run(
        [*git, "rev-parse", "main"], check=True, capture_output=True, encoding="utf-8"
    )
    subprocess.run([*git, "checkout", "-qB", "more", "main"], check=True)
    adds = "import requests\nrequests.get(address, verify=False)\n"
    (work / "more.py").write_text(adds, encoding="utf-8")
    subprocess.run([*git, "add", "-A"], check=True)
    env |= {"BASE_SHA": base.stdout.strip(), "INPUT_FAIL_ON": "medium"}
    subprocess.run([BASH, str(ROOT / "action" / "audit.sh")], cwd=work, env=env, check=True)
    said = (temp / "deprecify.md").read_text(encoding="utf-8")
    assert "**1 new problem, 0 fixed.**" in said and "Certificate check switched off" in said
    assert (temp / "deprecify-exit").read_text(encoding="utf-8").strip() == "1"
    out = (tmp_path / "out").read_text(encoding="utf-8")
    assert re.search(r"^score=\d+$", out, re.M) and f"report={temp.as_posix()}" in out
    assert (temp / "deprecify.html").is_file() and not (temp / "deprecify-base").exists()


def test_the_actions_pipes_read_all_their_input():
    """The scripts run with `set -o pipefail`: a reader that stops early (`head`, awk's
    `exit`) ends the writer with SIGPIPE, failing the step at random. Found in CI."""
    shared = (ROOT / "action" / "common.sh").read_text(encoding="utf-8")
    assert "--proto '=https'" in shared  # a kit comes over https only
    for script in ("audit.sh", "check.sh", "migrate.sh"):
        text = (ROOT / "action" / script).read_text(encoding="utf-8")
        assert "set -euo pipefail" in text and "common.sh" in text and "fetch_kit" in text
        assert "| head" not in text + shared and "; exit }" not in text + shared, script
