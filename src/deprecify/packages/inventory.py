"""Read every lockfile and manifest of a repository into one inventory.

A lockfile says exactly what gets installed, so it comes first. What a manifest asks for is
added when no lockfile in its folder, or in a folder above, has it: with its version when the
manifest pins one, and without when a range or nothing is written.
"""

from __future__ import annotations

import tomllib
from collections import defaultdict
from collections.abc import Callable
from pathlib import Path

import yaml

from deprecify.advisories.data import normal
from deprecify.models import Dependency
from deprecify.packages import java_lock, npm_lock, pnpm_lock, python_locks, yarn_lock
from deprecify.packages.manifests import elsewhere, exact, own_name
from deprecify.packages.model import Inventory, Lock, Package
from deprecify.scanner.manifests import read_manifests

LOCKS: dict[str, Callable[[str, str], Lock]] = {
    "uv.lock": python_locks.uv,
    "poetry.lock": python_locks.poetry,
    "Pipfile.lock": python_locks.pipfile,
    "package-lock.json": npm_lock.read,
    "npm-shrinkwrap.json": npm_lock.read,
    "yarn.lock": yarn_lock.read,
    "pnpm-lock.yaml": pnpm_lock.read,
    "gradle.lockfile": java_lock.read,
}
_WRONG = (OSError, ValueError, KeyError, TypeError, AttributeError, tomllib.TOMLDecodeError,
          yaml.YAMLError)  # fmt: skip


def _reader(path: Path) -> Callable[[str, str], Lock] | None:
    if path.suffix == ".lockfile" and path.parent.name == "dependency-locks":
        return java_lock.read
    return LOCKS.get(path.name)


def _covered(dep: Dependency, locked: dict[tuple[str, str], set[str]]) -> bool:
    """Whether a lockfile beside this manifest, or in a folder above it, has the package."""
    folders = {"", *(p.as_posix() for p in Path(dep.source).parents)} - {"."}
    return bool(locked[dep.ecosystem, normal(dep.ecosystem, dep.name)] & folders)


def read(root: Path, manifests: list[Path]) -> Inventory:
    """`manifests`: every manifest and lockfile, as scanner.files.walk() finds them."""
    found, rest = Inventory(), []
    locked: dict[tuple[str, str], set[str]] = defaultdict(set)
    for path in manifests:
        reader, file = _reader(path), path.relative_to(root).as_posix()
        if reader is None:
            rest.append(path)
            continue
        try:
            lock = reader(path.read_text(encoding="utf-8-sig"), file)
        except _WRONG:
            found.errors.append(file)
            continue
        found.packages += lock.packages
        found.roots[file] = lock.roots
        folder = path.parent.relative_to(root).as_posix().removeprefix(".")
        for package in lock.packages:
            locked[package.key].add(folder)
            found.own |= {(package.ecosystem, normal(package.ecosystem, n)) for n in lock.own}
    _asked(found, rest, root, locked)
    return found


def _asked(found: Inventory, manifests: list[Path], root: Path, locked: dict) -> None:
    for own in filter(None, map(own_name, manifests)):
        found.own.add((own[0], normal(*own)))
    asked, alone = defaultdict(list), {}
    for dep in read_manifests(root, manifests)[0]:
        name = (dep.ecosystem, normal(dep.ecosystem, dep.name))
        asked[name].append((dep.source, dep.specifier))
        if name in found.own or elsewhere(dep) or _covered(dep, locked):
            continue
        version = exact(dep)
        alone[(*name, version, dep.source)] = Package(
            dep.ecosystem, dep.name, version, dep.source, asked=dep.specifier
        )
    known = {p.key for p in [*found.packages, *alone.values()] if p.version}
    found.packages += [p for p in alone.values() if p.version or p.key not in known]
    found.asked = dict(asked)
    for package in found.packages:
        package.direct = package.key in asked
