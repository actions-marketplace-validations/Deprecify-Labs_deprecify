"""The release workflow's version rule (tools/release.py)."""

import subprocess
import sys
from pathlib import Path

import pytest

from tools import release

ROOT = Path(__file__).parent.parent


@pytest.mark.parametrize(
    ("message", "changed", "expected"),
    [
        ("Fix the scanner (#12)", ["src/deprecify/scanner/core.py"], "0.9.1"),
        ("Add a recipe [minor] (#13)", ["src/deprecify/migrate/x.py"], "0.10.0"),
        ("Deprecify 1.0 [MAJOR] (#14)", ["pyproject.toml"], "1.0.0"),
        ("Typo [skip release] (#15)", ["src/deprecify/cli/x.py"], None),
        ("Redesign the website (#16)", ["website/src/App.tsx", "CONTRIBUTING.md"], None),
        ("Update the README (#17)", ["README.md"], "0.9.1"),  # it is the PyPI page
        ("Fix the Action (#18)", ["action/migrate.sh"], "0.9.1"),
        ("Bump test tools (#19)", ["uv.lock"], None),
    ],
)
def test_what_a_merge_releases(message, changed, expected):
    assert release.plan("v0.9.0", message, changed) == expected


def test_a_manual_run_releases_regardless():
    assert release.plan("v0.9.0", "", ["website/x"], forced="minor") == "0.10.0"
    assert release.bump("v1.4.9", "patch") == "1.4.10"
    with pytest.raises(ValueError):
        release.bump("0.9.0", "patch")


def test_the_script_reads_the_newest_tag_and_what_changed(tmp_path):
    def git(*args):
        subprocess.run(["git", "-C", str(tmp_path), *args], check=True, capture_output=True)

    git("init", "-q", "-b", "main")
    git("config", "user.email", "t@example.invalid")
    git("config", "user.name", "t")
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "a.py").write_text("a = 1\n", encoding="utf-8")
    git("add", "-A")
    git("commit", "-qm", "one")
    git("tag", "v0.9.0")
    (tmp_path / "src" / "a.py").write_text("a = 2\n", encoding="utf-8")
    git("commit", "-qam", "two")

    def run(*args):
        command = [sys.executable, str(ROOT / "tools" / "release.py"), *args]
        return subprocess.run(
            command,
            cwd=tmp_path,
            capture_output=True,
            text=True,
            check=True,
            encoding="utf-8",
            errors="replace",
        )

    assert run("--message", "Fix a (#2)").stdout.strip() == "0.9.1"
    assert run("--message", "x [skip release]").stdout.strip() == ""
    assert run("--bump", "major").stdout.strip() == "1.0.0"
