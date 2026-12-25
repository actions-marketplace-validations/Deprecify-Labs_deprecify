"""Look at the changed copy again, so "fixed" is something that was checked."""

from __future__ import annotations

import shutil
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from deprecify import settings, textfile
from deprecify.audit import Audit, audit
from deprecify.audit.problem import UNUSED, Problem
from deprecify.compare import compare
from deprecify.fix.make import UPGRADE, Made
from deprecify.migrate import Note

MOST = 12  # packages compared


def _still(problem: Problem, found: dict[str, Problem], again: Audit) -> Problem | None:
    """An unused package is only gone when no manifest names it any more: whether something is
    unused can't be worked out without asking its registry."""
    if problem.kind != UNUSED:
        return found.get(problem.id)
    _, ecosystem, name = problem.id.split(":", 2)
    return problem if (ecosystem, name) in again.stock.needed else None


def _missing(again: Audit, made: Made, say: Callable[[str], None]) -> list[Note]:
    """Names that the changed code uses and that the new version of a package doesn't have."""
    public = {p.key: p.name for p in again.packages.packages if p.public}
    moves = [(step, *max(step.fixes.items())) for step in made.steps
             if step.fixes and not step.remove and step.key in public][:MOST]  # fmt: skip
    if not moves or not settings.load().lookups:
        return []
    say("Comparing the old packages with the new ones")

    def ask(move: tuple) -> list[Note]:
        step, have, to = move
        gone = compare(again.stock.root, again.stock.usage, *step.key, have, to).gone
        return [Note(at["file"], at["line"], UPGRADE,
                     f"{step.name} {to} doesn't have {one['name']}, which this line uses")
                for one in gone for at in one["places"]]  # fmt: skip

    with ThreadPoolExecutor(4) as pool:
        return [note for notes in pool.map(ask, moves) for note in notes]


def left(
    tree: Path, made: Made, problems: list[Problem], skip: tuple[str, ...], work: Path,
    say: Callable[[str], None] = lambda step: None,
) -> dict[str, dict]:  # fmt: skip
    """The problems that are still there with the change: id -> {"places", "fix", "by"}.
    `by`: the packages that bring it in, when it can't move before they do. What the new
    versions no longer have is added to the notes."""
    changed = work / "checked"
    shutil.copytree(tree, changed, symlinks=True)
    for change in made.report.changes:
        like = (tree / change.file).read_bytes()
        textfile.write(changed / change.file, change.after, like=like)
    again = audit(changed, exclude=skip, remember=False, offline=True)
    made.report.notes += _missing(again, made, say)
    shutil.rmtree(changed, ignore_errors=True)
    found = {p.id: p for p in again.found}
    still = [now for p in problems if (now := _still(p, found, again))]
    return {
        p.id: {
            "places": [{"file": s.file, "line": s.line, "what": s.what} for s in p.places],
            "fix": p.fix,
            "by": p.details.get("Brought in by", ""),
        }
        for p in still
    }
