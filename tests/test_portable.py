"""Code that behaves the same on Windows, macOS and Linux.

Text read or written without an encoding uses the system's: UTF-8 on macOS and Linux,
an old code page (cp1252) on most Windows machines, where a "→" or an "é" then fails
or turns into something else. So every text file and every command's text output names
UTF-8. Paths in findings use forward slashes on every OS, like the SARIF that GitHub reads.
"""

from __future__ import annotations

import ast
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
from typer.testing import CliRunner

from deprecify import textfile
from deprecify.cli import app

ROOT = Path(__file__).parent.parent
TEXT_CALLS = {"read_text", "write_text", "open"}
COMMANDS = {"run", "check_output", "Popen"}
NOT_FILES = {
    "webbrowser",
    "tarfile",
    "zipfile",
    "archive",
    "opener",
    "Image",
}  # their open() isn't a file


def _no_encoding(call: ast.Call) -> bool:
    words = {k.arg for k in call.keywords}
    func = call.func
    name = getattr(func, "attr", getattr(func, "id", None))
    if "encoding" in words or None in words:  # None: **settings, which carry it
        return False
    if name in COMMANDS:
        return any(k.arg == "text" and getattr(k.value, "value", False) for k in call.keywords)
    if name not in TEXT_CALLS or getattr(getattr(func, "value", None), "id", None) in NOT_FILES:
        return False
    if name == "read_text" and call.args:  # read_text("utf-8"): given by position
        return False
    if name == "open":
        modes = call.args[1:2] if isinstance(func, ast.Name) else call.args[:1]
        modes += [k.value for k in call.keywords if k.arg == "mode"]
        return not any("b" in str(getattr(m, "value", "")) for m in modes)
    return True


def test_git_ignores_none_of_our_files() -> None:
    """.gitignore came from a template, and one of its names can be a folder of ours: `parts/`
    kept two files of the website out of a commit, so it only built where they were written."""
    if shutil.which("git") is None or not (ROOT / ".git").exists():
        pytest.skip("not a Git checkout")
    ours = ["action", "benchmarks", "docs", "src", "tests", "tools", "watch",
            "website/public", "website/scripts", "website/src"]  # fmt: skip
    said = subprocess.run(
        ["git", "ls-files", "--others", "--ignored", "--exclude-standard", "--", *ours],
        cwd=ROOT, capture_output=True, text=True, encoding="utf-8", check=True,
    )  # fmt: skip
    made = ("__pycache__/", ".DS_Store", "data/RELEASED")  # by Python, macOS and a release
    lost = [file for file in said.stdout.splitlines() if not any(name in file for name in made)]
    assert not lost, f"Git ignores these, so nobody else gets them: {lost}"


def test_every_text_file_and_command_output_names_its_encoding() -> None:
    files = [p for d in ("src", "tools", "tests") for p in sorted((ROOT / d).rglob("*.py"))]
    found = [
        f"{path.relative_to(ROOT).as_posix()}:{call.lineno}"
        for path in files
        for call in ast.walk(ast.parse(path.read_bytes()))
        if isinstance(call, ast.Call) and _no_encoding(call)
    ]
    assert not found, 'Name the encoding (encoding="utf-8") at: ' + ", ".join(found)


def test_paths_in_findings_use_forward_slashes(tmp_path: Path) -> None:
    (tmp_path / "pkg" / "sub").mkdir(parents=True)
    (tmp_path / "pkg" / "sub" / "app.py").write_text(
        'from openai import OpenAI\nOpenAI().completions.create(model="text-davinci-003")\n',
        encoding="utf-8",
    )
    result = CliRunner().invoke(app, ["check", str(tmp_path), "--format", "json"])
    assert "pkg/sub/app.py" in result.output and "pkg\\\\sub" not in result.output


def test_output_is_utf8_even_where_the_system_says_otherwise(monkeypatch) -> None:
    import io

    from deprecify import cli

    raw = io.BytesIO()
    monkeypatch.setattr(sys, "stdout", io.TextIOWrapper(raw, encoding="cp1252"))
    cli._utf8()
    print("→ é", end="")
    sys.stdout.flush()
    assert raw.getvalue().decode("utf-8") == "→ é"


def test_a_windows_file_keeps_its_line_endings(tmp_path: Path) -> None:
    file = tmp_path / "a.txt"
    textfile.write(file, "one\r\ntwo\nthree\n", like=b"one\r\nthree\r\n")
    assert file.read_bytes() == b"one\r\ntwo\r\nthree\r\n"
    textfile.write(file, "one\ntwo\n", like=b"one\n")  # a Unix file stays Unix
    assert file.read_bytes() == b"one\ntwo\n"


def test_fixing_windows_files_adds_no_unix_line_endings(tmp_path: Path) -> None:
    fixture = ROOT / "tests" / "recipes" / "aws-java-sdk-s3-v2" / "maven-app" / "before"
    shutil.copytree(fixture, tmp_path, dirs_exist_ok=True)
    files = [p for p in tmp_path.rglob("*") if p.is_file()]
    for file in files:
        file.write_bytes(file.read_bytes().replace(b"\r\n", b"\n").replace(b"\n", b"\r\n"))
    before = {file: file.read_bytes() for file in files}
    assert CliRunner().invoke(app, ["migrate", str(tmp_path), "--apply"]).exit_code == 0
    changed = [file for file in files if file.read_bytes() != before[file]]
    assert changed  # the recipe did rewrite them
    expected = fixture.parent / "after"
    for file in changed:
        assert file.read_bytes().replace(b"\r\n", b"").count(b"\n") == 0, file.name
        want = (expected / file.relative_to(tmp_path)).read_bytes().replace(b"\r\n", b"\n")
        assert file.read_bytes() == want.replace(b"\n", b"\r\n"), file.name  # no extra lines


def test_the_local_sandbox_explains_a_missing_sh(tmp_path: Path, monkeypatch) -> None:
    from deprecify.verify import local

    monkeypatch.setenv("PATH", str(tmp_path))  # nothing to run here, sh included
    done = local.Local(tmp_path / "cache").run(
        tmp_path, "true", network=False, timeout=30, image=""
    )
    assert done.code == 127 and "WSL" in done.output


def test_verify_copies_a_windows_file_as_it_is(tmp_path: Path) -> None:
    """Text mode on Windows writes \r\n for \n, so a CRLF file became \r\r\n: two line
    breaks each, which moved every line number the coverage check reads."""
    from deprecify.verify import runner

    (tmp_path / "repo").mkdir()
    (tmp_path / "repo" / "app.py").write_bytes(b"a = 1\r\nb = 2\r\n")
    copy = runner.copy(tmp_path / "repo", tmp_path / "copy", {"app.py": "a = 1\r\nb = 3\r\n"})
    assert (copy / "app.py").read_bytes() == b"a = 1\r\nb = 3\r\n"


def test_assistant_setup_keeps_a_windows_file_windows(tmp_path: Path) -> None:
    from deprecify.assistants.setup_files import write

    (tmp_path / "AGENTS.md").write_bytes(b"# Our rules\r\n\r\nBe kind.\r\n")
    write("codex", tmp_path)
    data = (tmp_path / "AGENTS.md").read_bytes()
    assert data.startswith(b"# Our rules\r\n\r\nBe kind.\r\n") and b"is_retired" in data
    assert data.replace(b"\r\n", b"").count(b"\n") == 0
