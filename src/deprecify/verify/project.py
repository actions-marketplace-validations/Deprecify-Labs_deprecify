"""How to install a Python project and run its tests: which Python, what to install."""

from __future__ import annotations

import re
import tomllib
from dataclasses import dataclass, field
from pathlib import Path

from deprecify.deprecations.versions import satisfies, valid_spec

PYTHONS = ("3.10", "3.11", "3.12", "3.13", "3.14")  # what the sandbox images offer
DEFAULT = "3.12"
REQUIREMENTS = (
    "requirements.txt", "requirements-dev.txt", "requirements-test.txt",
    "requirements_dev.txt", "dev-requirements.txt", "test-requirements.txt",
    "requirements/dev.txt", "requirements/test.txt",
)  # fmt: skip
TEST_EXTRAS = ("dev", "test", "tests", "testing")


@dataclass
class Plan:
    python: str
    install: list[str] = field(default_factory=list)  # arguments to `uv pip install`
    groups: list[str] = field(default_factory=list)  # dependency groups, installed with --group


def _spec(spec: str) -> str:
    """Poetry's ^3.11 and ~3.11, and ~=3.11, as comparisons the matcher reads."""
    spec = spec.replace(" ", "")
    caret = re.fullmatch(r"(?:[\^~]|~=)(\d+)\.(\d+)(?:\.\d+)?", spec)
    return f">={caret[1]}.{caret[2]},<{int(caret[1]) + 1}" if caret else spec


def python_for(root: Path, data: dict) -> str:
    pinned = root / ".python-version"
    if pinned.is_file():
        version = ".".join(pinned.read_text(encoding="utf-8").strip().split(".")[:2])
        if version in PYTHONS:
            return version
    spec = data.get("project", {}).get("requires-python") or (
        data.get("tool", {}).get("poetry", {}).get("dependencies", {}).get("python")
    )
    spec = _spec(spec) if isinstance(spec, str) else ""
    if not valid_spec(spec):
        return DEFAULT
    fits = [v for v in PYTHONS if satisfies(f"{v}.0", spec)]
    return fits[0] if fits else DEFAULT


def has_tests(root: Path) -> bool:
    markers = ("conftest.py", "pytest.ini", "tox.ini", "setup.cfg")
    if any((root / m).is_file() for m in markers[:2]):
        return True
    for folder in ("tests", "test"):
        if any((root / folder).rglob("test_*.py")) or any((root / folder).rglob("*_test.py")):
            return True
    return any(root.glob("test_*.py"))


def _only_an_app(root: Path, data: dict) -> bool:
    """It isn't a package, as uv sees it, so only what it needs is installed: a build would fail
    on an app with two folders of code. Its tests find the code in the folder they run in."""
    tools = data.get("tool", {})
    said = tools.get("uv", {}).get("package")
    if "project" not in data or data["project"].get("dynamic"):
        return False
    built = "build-system" in data or "poetry" in tools
    built = built or (root / "setup.py").is_file() or (root / "src").is_dir()
    return not (said if isinstance(said, bool) else built)


def plan(root: Path) -> Plan | None:
    """How to set up `root`, or None when it has no pytest tests to run."""
    if not has_tests(root):
        return None
    pyproject = root / "pyproject.toml"
    data = tomllib.loads(pyproject.read_text(encoding="utf-8")) if pyproject.is_file() else {}
    found = Plan(python_for(root, data))
    extras = set(data.get("project", {}).get("optional-dependencies", {})) & set(TEST_EXTRAS)
    if _only_an_app(root, data):
        found.install.append(
            " ".join(["-r pyproject.toml", *(f"--extra {e}" for e in sorted(extras))])
        )
    elif data.get("project") or data.get("tool", {}).get("poetry") or (root / "setup.py").is_file():
        found.install.append(f"-e .[{','.join(sorted(extras))}]" if extras else "-e .")
    found.groups = sorted(set(data.get("dependency-groups", {})) & set(TEST_EXTRAS))
    for name in REQUIREMENTS:
        if (root / name).is_file():
            found.install.append(f"-r {name}")
    found.install.append("pytest coverage")
    return found
