"""The message for a missing extra: the copy that's running, and the command that fixes it."""

import sys
import tomllib
from pathlib import Path

import pytest

from deprecify import extras


@pytest.fixture
def copy(tmp_path, monkeypatch):
    """Pretend Deprecify runs from an environment with these marker files and packages."""

    def make(*markers, folder="env", has=(), python="/env/bin/python"):
        prefix = tmp_path / folder
        prefix.mkdir(parents=True)
        for marker in markers:
            (prefix / marker).touch()
        monkeypatch.setattr(sys, "prefix", str(prefix))
        monkeypatch.setattr(sys, "executable", python)
        monkeypatch.setattr(extras, "find_spec", lambda name: name if name in has else None)
        return prefix

    return make


def test_every_extra_in_pyproject_is_known():
    project = tomllib.loads(
        (Path(__file__).parent.parent / "pyproject.toml").read_text(encoding="utf-8")
    )
    declared = project["project"]["optional-dependencies"]
    assert declared.pop("ui") == []  # from 1.x: it still installs, and adds nothing
    assert {name: len(needs) for name, needs in declared.items()} == {
        name: len(modules) for name, modules in extras.EXTRAS.items()
    }


def test_uv_and_pipx_keep_the_extras_already_there(copy):
    copy("uv-receipt.toml", folder="uv", has=("mcp",))
    assert extras.command("ai") == 'uv tool install "deprecify[ai,mcp]"'
    copy("pipx_metadata.json", folder="pipx", has=("anthropic", "keyring"))
    assert extras.command("mcp") == 'pipx install --force "deprecify[ai,mcp]"'


def test_pip_installs_into_the_python_that_is_running(copy):
    copy(folder="a", has=("pip", "mcp"))
    assert extras.command("ai") == '/env/bin/python -m pip install "deprecify[ai]"'
    copy(folder="b", has=("pip",), python="/my env/bin/python")
    assert extras.command("mcp") == '"/my env/bin/python" -m pip install "deprecify[mcp]"'
    copy(folder="c")  # made with `uv venv`: no pip in it
    assert extras.command("mcp") == 'uv pip install --python /env/bin/python "deprecify[mcp]"'
    assert "(installed with uv pip)" in extras.missing("the MCP server", "mcp")


def test_uvx(copy):
    copy(folder="archive-v0/abc")
    assert extras.command("mcp") == 'uvx --from "deprecify[mcp]" deprecify'
    assert "(run with uvx)" in extras.missing("the MCP server", "mcp")


def test_the_message_names_the_copy_that_is_running(copy):
    prefix = copy("uv-receipt.toml")
    text = extras.missing("the MCP server", "mcp", ImportError("No module named 'mcp'"))
    assert f"  {prefix} (installed with uv)\n" in text
    assert text.endswith('Add it with:\n  uv tool install "deprecify[mcp]"')


def test_an_extra_that_is_there_but_broken_is_not_called_missing(copy):
    copy(has=("mcp",))
    text = extras.missing("the MCP server", "mcp", ImportError("bad wheel"))
    assert "couldn't start: bad wheel" in text and "install" not in text
