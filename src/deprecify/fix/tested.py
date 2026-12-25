"""What a test run says about a fix, in words."""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field

from deprecify.verify.runner import Run

PASSED, BROKEN, NOT = "passed", "broken", "not tested"
NO_DOCKER = (
    "Your tests only run in a container, so that nothing can touch this computer. Start Docker, "
    "then try again."
)
OTHER = (
    "Your tests run with {runner}, and this change is in another language, so they can't check it."
)
SKIPPED = "You stopped the tests."
NO_TESTS = (
    "No tests were found that Deprecify can run (pytest, Jest, Vitest, Mocha, node --test, "
    "Maven or Gradle). Check this change by hand."
)


@dataclass
class Tested:
    state: str = NOT
    why: str = ""  # what the state means here, in a sentence or two
    before: str = ""  # "42 passed"
    after: str = ""
    broke: list[str] = field(default_factory=list)  # tests that passed before and fail now
    output: str = ""  # what the tools printed, when something is wrong


def counted(found: Run) -> str:
    order = ("passed", "failed", "skipped")
    counts = Counter(found.outcomes.values())
    return ", ".join(f"{counts[name]} {name}" for name in order if counts[name]) or "no tests"


def didnt_run(why: str, error: str) -> Tested:
    first, _, rest = error.partition("\n")
    return Tested(NOT, f"{why} {first[:1].upper()}{first[1:].rstrip(':.')}.", output=rest.strip())


def lost(before: Run, after: Run) -> list[str]:
    """Tests that passed before and aren't there now: a file of them may no longer load. A test
    whose name has the model in it only got another name, and passes under that one."""
    passed = {test for test, result in before.outcomes.items() if result == "passed"}
    new = [t for t, result in after.outcomes.items() if result == "passed" and t not in passed]
    gone = sorted(passed - set(after.outcomes))
    return gone if len(gone) > len(new) else []


def fails(broke: list[str]) -> str:
    return "fails" if len(broke) == 1 else "fail"


def missed(files: list[str]) -> str:
    if not files:
        return "Nothing that passed before fails, and passing tests ran every change."
    shown = files[0] if len(files) == 1 else f"{files[0]} and {len(files) - 1} more"
    return f"Nothing that passed before fails. No test runs all of the change in {shown}, " \
           "so look at that part yourself."  # fmt: skip
