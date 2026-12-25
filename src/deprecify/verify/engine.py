"""`verify()`: run the project's tests before and after a migration, in a sandbox."""

from __future__ import annotations

import tempfile
from collections.abc import Callable, Iterable
from pathlib import Path

from deprecify.migrate import FileChange, MigrationReport, migrate
from deprecify.verify import ai_step, mocks, plans
from deprecify.verify.model import REVIEW, Label, Verification, label, newly_failed
from deprecify.verify.runner import copy, run

STEPS = {
    "before": "Installing the project and running its tests, before the migration",
    "after": "Installing the migrated copy and running its tests",
    "kept": "Running the tests again without the recipes that broke them",
}
NO_AI = "no AI fixes were asked for: one is only kept when the tests run with it, and {why}"
Propose = Callable[[MigrationReport], tuple[list[FileChange], list[str]]]


def verify(
    report: MigrationReport,
    sandbox,
    *,
    exclude: Iterable[str] = (),
    timeout: int = 900,
    remigrate: Callable[..., MigrationReport] = migrate,
    say: Callable[[str], None] = lambda text: None,
    propose: Propose | None = None,
    mock: dict[str, dict] | None = None,
) -> Verification:
    """Label each change in `report`. A recipe whose changes make a passing test fail is
    taken out of `kept`, the report to apply. With `propose`, AI fixes are asked for once
    the recipes are settled, and kept only when the tests pass and ran them. `mock` maps a
    provider ("openai") to an OpenAPI document its mock answers from, during the tests."""
    root, exclude = Path(report.root), tuple(exclude)
    result = Verification(sandbox.name, report)
    cache = getattr(sandbox, "cache", Path.home() / ".cache" / "deprecify")
    files = [c.file for c in report.changes]
    plan = plans.choose(root, files, cache)
    if plan is not None and mock and plan.kind != "python":
        plan, result.error = None, "--mock runs with Python projects' tests only, so far"
    if plan is None or (not report.changes and propose is None):
        reason = result.error or (plans.NONE if plan is None else "nothing changed")
        result.labels = [Label(c.file, c.recipes, REVIEW, reason) for c in report.changes]
        result.ai_notes = [NO_AI.format(why="this project has none")] if propose else []
        return result
    with tempfile.TemporaryDirectory(prefix="deprecify-") as temp:
        work = Path(temp)

        def test(name: str, changed: MigrationReport, message: str = ""):
            say(message or STEPS.get(name, f"Testing {name.removeprefix('only-')} on its own"))
            tree = copy(root, work / name, {c.file: c.after for c in changed.changes})
            prefix = mocks.place(tree, mock) if mock else ""
            return run(
                tree, plans.choose(tree, files, cache, plan.kind) or plan, sandbox, timeout, prefix
            )

        result.before = test("before", MigrationReport(str(root), []))
        if result.before.error:
            result.error = f"the tests don't run before the migration: {result.before.error}"
            result.labels = [Label(c.file, c.recipes, REVIEW, result.error) for c in report.changes]
            result.ai_notes = [NO_AI.format(why="they don't run")] if propose else []
            return result
        result.after = test("after", report) if report.changes else result.before
        if newly_failed(result.before, result.after):
            _leave_out_breakers(result, root, exclude, remigrate, test)
        result.labels = [label(c, result.after, plan.files) for c in result.kept.changes]
        if propose is not None:
            fixes, result.ai_notes = propose(result.kept)
            ai_step.check(result, fixes, test)
        return result


def _leave_out_breakers(result: Verification, root: Path, exclude, remigrate, test) -> None:
    """Find which recipes make tests fail by testing each alone, and keep the others."""
    report, failed = result.kept, newly_failed(result.before, result.after)
    result.migrated = result.after
    recipes = sorted({r for change in report.changes for r in change.recipes})
    for recipe in recipes if len(recipes) > 1 else ():
        alone = remigrate(root, [recipe], exclude=exclude)
        broke = newly_failed(result.before, test(f"only-{recipe}", alone))
        if broke:
            result.broken[recipe] = broke
    if not result.broken:  # only together, or one recipe: all of them answer for it
        result.broken = dict.fromkeys(recipes, failed)
    good = [r for r in recipes if r not in result.broken]
    empty = MigrationReport(str(root), report.recipes)
    result.kept = remigrate(root, good, exclude=exclude) if good else empty
    result.after = test("kept", result.kept) if result.kept.changes else result.before
