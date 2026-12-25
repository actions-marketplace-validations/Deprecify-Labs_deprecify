"""Run the project's own tests before and after a fix, and say what that proves. There are
three answers: they pass, they break, or it's not tested. "Safe" is never one of them."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from deprecify.fix.tested import (
    BROKEN,
    NO_TESTS,
    NOT,
    OTHER,
    PASSED,
    Tested,
    counted,
    didnt_run,
    fails,
    lost,
    missed,
)
from deprecify.fix.upgrade import Step
from deprecify.migrate import FileChange
from deprecify.verify import plans
from deprecify.verify.installed import installed
from deprecify.verify.model import REVIEW, label, newly_failed
from deprecify.verify.runner import copy, run


def _same_version(steps: list[Step], tree: Path) -> str:
    """A package that should have moved but that the tests still ran with in its old version,
    or that wasn't there at all."""
    for step in steps:
        have = installed(tree, step.ecosystem, step.name)
        if have is None:
            return f"The tests ran without {step.name}, so they say nothing about it."
        if have and have in step.fixes:
            return f"The tests ran with {step.name} {have}, not with the new version."
    return ""


def check(
    tree: Path, steps: list[Step], changes: list[FileChange], sandbox, work: Path,
    say: Callable[[str], None], timeout: int = 900,
) -> Tested:  # fmt: skip
    """`tree`: the copy without the changes. `work`: an empty folder for the test runs.
    `steps`: the packages that have another version with the changes."""
    files = [change.file for change in changes]
    plan = plans.choose(tree, files, sandbox.cache)
    if plan is None:
        return Tested(NOT, NO_TESTS)
    if not any(plans.reaches(plan, file) for file in files):
        return Tested(NOT, OTHER.format(runner=plan.runner))
    say(f"Running your tests on your last commit, with {plan.runner}")
    before = run(copy(tree, work / "before", {}), plan, sandbox, timeout)
    if before.error:
        return didnt_run("Your tests don't run without the change either, so they can't check it.",
                       before.error)  # fmt: skip
    say("Running them again with the change")
    changed = copy(tree, work / "after", {c.file: c.after for c in changes})
    plan = plans.choose(changed, files, sandbox.cache, plan.kind) or plan
    after = run(changed, plan, sandbox, timeout)
    if after.error:
        found = didnt_run("With the change, your tests don't run any more.", after.error)
        found.state, found.before = BROKEN, counted(before)
        return found
    broke, gone = sorted(newly_failed(before, after)), lost(before, after)
    told = Tested(PASSED, "", counted(before), counted(after), broke or gone)
    if gone and not broke:
        count = "One test" if len(gone) == 1 else f"{len(gone)} tests"
        told.state = BROKEN
        told.why = (
            f"{count} that passed before {'does' if len(gone) == 1 else 'do'}n't run any more."
        )
    elif broke:
        count = "One test" if len(broke) == 1 else f"{len(broke)} tests"
        told.state, told.why = BROKEN, f"{count} that passed before {fails(broke)} now."
    if told.state == BROKEN:
        told.output = after.said
    elif "passed" not in after.outcomes.values():
        told.state, told.why = NOT, "No test passes, before or after, so they show nothing."
    elif same := _same_version(steps, changed):
        told.state, told.why = NOT, same
    else:
        labels = [label(change, after, plan.files) for change in changes]
        told.why = missed([x.file for x in labels
                           if x.label == REVIEW or not plans.reaches(plan, x.file)])  # fmt: skip
    return told
