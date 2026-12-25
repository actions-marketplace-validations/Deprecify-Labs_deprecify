"""Which versions the sandbox works with: the ones a lockfile names, and the ones installed."""

from __future__ import annotations

import json
import re
from collections import defaultdict
from pathlib import Path

from deprecify.advisories.data import normal
from deprecify.known_apis import NPM, PYPI
from deprecify.packages import read
from deprecify.verify.runner import OUT

LOCKED = f"{OUT}/locked.txt"
LOCKS = ("uv.lock", "poetry.lock", "Pipfile.lock")


def keep_locked(tree: Path) -> bool:
    """Write the versions a Python lockfile names as constraints, so the tests run with those
    and not with the newest ones. One that differs from system to system is left out."""
    locks = [tree / name for name in LOCKS if (tree / name).is_file()]
    found, inventory = defaultdict(set), read(tree, locks)
    for package in inventory.packages:
        if package.version and package.public and package.key not in inventory.own:
            found[package.name].add(package.version)
    rows = [f"{name}=={min(v)}" for name, v in sorted(found.items()) if len(v) == 1]
    if rows:
        (tree / LOCKED).parent.mkdir(exist_ok=True)
        (tree / LOCKED).write_text("\n".join(rows) + "\n", encoding="utf-8")
    return bool(rows)


def installed(tree: Path, ecosystem: str, name: str) -> str | None:
    """The version the tests ran with, "" when this can't tell, and None when it wasn't there."""
    if ecosystem == PYPI:
        for info in tree.glob(".venv/lib/python*/site-packages/*.dist-info"):
            found = re.fullmatch(r"(.+)-([^-]+)\.dist-info", info.name)
            if found and normal(PYPI, found[1]) == normal(PYPI, name):
                return found[2]
        return None if (tree / ".venv").is_dir() else ""
    if ecosystem == NPM:
        folder = tree / "node_modules"
        if folder.is_dir() and not (folder / ".pnpm").is_dir() and not (folder / name).is_dir():
            return None  # pnpm keeps what others bring in elsewhere
        try:
            text = (folder / name / "package.json").read_text(encoding="utf-8")
            return str(json.loads(text).get("version", ""))
        except (OSError, ValueError, AttributeError):
            return ""
    return ""
