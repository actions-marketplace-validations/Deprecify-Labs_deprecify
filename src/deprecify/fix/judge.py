"""What can be said about a change: whether it was tested, and why there is none."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from deprecify.advisories.data import normal
from deprecify.audit.problem import Problem
from deprecify.fix import testing
from deprecify.fix.make import Made
from deprecify.fix.tested import NO_DOCKER, Tested

NO_CHANGE = "There is nothing here that Deprecify can change by itself. Follow the steps instead."
UNSAVED = (
    "The code with this problem isn't in your last commit yet, and a fix starts there. "
    "Commit your work first, then try again."
)


def why_nothing(problems: list[Problem], unsaved: list[str]) -> str:
    places = {place.file for problem in problems for place in problem.places}
    return UNSAVED if places & set(unsaved) else NO_CHANGE


def test(
    tree: Path, made: Made, problems: list[Problem], left: dict[str, dict], sandbox, work: Path,
    say: Callable[[str], None],
) -> Tested:  # fmt: skip
    if sandbox is None:
        return Tested(why=NO_DOCKER)
    if not made.report.changes:
        return Tested(why="There is no changed file to test.")
    # Packages that didn't move, because something else asks for the old version
    stuck = {normal(**p.package) for p in problems if p.id in left and p.package}
    moved = [step for step in made.steps if step.key[1] not in stuck]
    return testing.check(tree, moved, made.report.changes, sandbox, work, say)
