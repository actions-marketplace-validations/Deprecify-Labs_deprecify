"""Which packages the app itself needs, and which are only for the people who work on it."""

from __future__ import annotations

import json
import re
import tomllib
from collections import defaultdict
from pathlib import Path

from deprecify.advisories.data import normal
from deprecify.known_apis import NPM, PYPI
from deprecify.packages.model import Inventory
from deprecify.scanner.manifests.pypi import read_setup_cfg, read_setup_py
from deprecify.scanner.manifests.requirements import parse_requirement, read_requirements

# requirements-dev.txt, requirements/test.txt, docs-requirements.txt
_DEV_FILE = re.compile(
    r"(^|[-_./])(dev|develop|development|tests?|testing|docs?|lint|ci|check|checks|types?|typing"
    r"|format|benchmarks?|build)([-_./]|$)",
    re.I,
)
_WRONG = (OSError, ValueError, KeyError, TypeError, AttributeError, SyntaxError)
Names = dict[tuple[str, str], list[str]]  # (registry, name) -> the files that ask for it


def _pyproject(data: dict) -> list[str]:
    project = [parse_requirement(line) for line in data.get("project", {}).get("dependencies", [])]
    poetry = data.get("tool", {}).get("poetry", {}).get("dependencies", {})
    needed = [
        name
        for name, spec in poetry.items()
        if name.lower() != "python" and not (isinstance(spec, dict) and spec.get("optional"))
    ]
    return [*(found[0] for found in project if found), *needed]


def _main(path: Path, root: Path) -> tuple[str, list[str]] | None:
    """(registry, names) the app needs to run; None for a file that can't tell the two apart."""
    name, file = path.name, path.relative_to(root).as_posix()
    if name == "package.json":
        return NPM, list(json.loads(path.read_text(encoding="utf-8-sig")).get("dependencies") or {})
    if name == "pyproject.toml":
        return PYPI, _pyproject(tomllib.loads(path.read_text(encoding="utf-8-sig")))
    if name == "Pipfile":
        return PYPI, list(tomllib.loads(path.read_text(encoding="utf-8-sig")).get("packages", {}))
    if name == "setup.py":
        return PYPI, [d.name for d in read_setup_py(path, root)]
    if name == "setup.cfg":
        return PYPI, [d.name for d in read_setup_cfg(path, root)]
    if name.endswith(".txt"):
        dev = _DEV_FILE.search(file.removesuffix(".txt"))
        return PYPI, [] if dev else [d.name for d in read_requirements(path, root)]
    return None


def main_names(root: Path, manifests: list[Path]) -> Names:
    found: Names = defaultdict(list)
    for path in manifests:
        try:
            said = _main(path, root)
        except _WRONG:
            continue  # the scan already says that it couldn't read this file
        for name in said[1] if said else ():
            found[said[0], normal(said[0], name)].append(path.relative_to(root).as_posix())
    return dict(found)


def mark_dev(inventory: Inventory, needed: Names, files: set[str]) -> None:
    """Packages from a yarn.lock, a uv.lock or a manifest don't say which are only for
    development. Walk each file's tree from what the app needs: the rest is."""
    by_file = defaultdict(dict)
    for package in inventory.packages:
        if package.file in files and package.ecosystem in (PYPI, NPM):
            by_file[package.file][package.id or package.name] = package
    for packages in by_file.values():
        todo = [id for id, package in packages.items() if package.key in needed]
        if not todo:
            continue  # nothing in it is named as needed, so nobody can tell
        seen = set()
        while todo:
            id = todo.pop()
            if id not in seen and id in packages:
                seen.add(id)
                todo += packages[id].requires
        for id, package in packages.items():
            package.dev = id not in seen
