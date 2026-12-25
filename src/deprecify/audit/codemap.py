"""How much code each file has, as folders inside folders: what the Code map draws."""

from __future__ import annotations

from collections.abc import Iterable
from pathlib import Path

from deprecify.audit.problem import Problem

OTHER = 200  # lines: a lock file of 30,000 lines isn't more code than the app itself


def with_places(root: Path, lines: dict[str, int], problems: Iterable[Problem]) -> dict[str, int]:
    """`lines` of every source file, and of the other files that a problem is in."""
    found = dict(lines)
    for file in {place.file for problem in problems for place in problem.places} - found.keys():
        try:
            with (root / file).open("rb") as body:
                found[file] = min(OTHER, sum(1 for _ in body))
        except OSError:
            continue  # the problem is still in the list
    return found


def tree(lines: dict[str, int]) -> dict:
    """{"app": {"api.py": 120, "services": {...}}}: a number is a file, and its lines."""
    top: dict = {}
    for file, count in sorted(lines.items()):
        *folders, name = file.split("/")
        here = top
        for folder in folders:
            here = here.setdefault(folder, {})
        here[name] = max(1, count)
    return top
