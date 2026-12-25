"""Which lockfiles a change to some packages reaches."""

from __future__ import annotations

from pathlib import Path

from deprecify.fix.upgrade.step import Step
from deprecify.packages import read


def _beside(file: str, locks: dict[str, str], ecosystem: str) -> str | None:
    """The lockfile in the folder of a manifest, or in the closest folder above it."""
    for folder in Path(file).parents:
        for lock, kind in locks.items():
            if kind == ecosystem and Path(lock).parent == folder:
                return lock
    return None


def affected(tree: Path, locks: dict[str, str], steps: list[Step], changed: list[str]) -> list[str]:
    """Those that hold a package that moves, or that lie beside a manifest that changed.
    `locks`: file -> its registry."""
    wanted, found = {step.key: step for step in steps}, set()
    for package in read(tree, [tree / lock for lock in locks]).packages:
        step = wanted.get(package.key)
        if step and (step.remove or not step.fixes or package.version in step.fixes):
            found.add(package.file)
    for step in steps:
        found |= {_beside(file, locks, step.ecosystem) or "" for file in changed}
    return sorted(found - {""})
