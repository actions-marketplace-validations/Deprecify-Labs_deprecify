"""What an audit gives: the problems, what the project ignores, and what it is built on."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

from deprecify.advisories import SecurityList
from deprecify.audit import licences, saved
from deprecify.audit.choices import Choices, Ignore
from deprecify.audit.problem import KINDS, LICENCE, SEVERITIES, SHUTDOWN, Problem
from deprecify.audit.since import Since
from deprecify.audit.stock import Stock
from deprecify.deprecations import CheckReport
from deprecify.packages import Inventory


def urgency(problem: Problem) -> tuple:
    """The most serious first, the app's own code before its tests, the earliest date first."""
    return (
        SEVERITIES.index(problem.severity),
        problem.part != "code",
        problem.due or "9999",
        KINDS.index(problem.kind),
        problem.id,
    )


@dataclass
class Audit:
    check: CheckReport
    repo: dict  # its name, branch, commit and address
    choices: Choices  # what deprecify.toml says
    scanned: datetime
    stock: Stock
    found: list[Problem] = field(default_factory=list)  # everything, the most urgent first
    problems: list[Problem] = field(default_factory=list)  # without what the project ignores
    ignored: list[tuple[Problem, Ignore]] = field(default_factory=list)
    days: list[dict] = field(default_factory=list)  # saved scans, one a day
    checked: tuple[str, ...] = (SHUTDOWN,)  # the kinds this audit looked for, all the way
    security: SecurityList = field(default_factory=SecurityList)
    since: Since | None = None  # what is new, when it is compared with an earlier report
    lines: dict[str, int] = field(default_factory=dict)  # of each file: the Code map's boxes

    @property
    def packages(self) -> Inventory:
        return self.stock.inventory

    def settle(self, choices: Choices, remember: bool) -> None:
        """Judge the licences, set apart what `choices` ignores, and save the day. Called again
        when somebody changes a choice, so the page changes at once, without another scan."""
        self.choices, day = choices, self.check.as_of
        rest = [problem for problem in self.found if problem.kind != LICENCE]
        self.found = sorted(rest + licences.problems(self.stock, choices.licences), key=urgency)
        self.problems, self.ignored = choices.split(self.found, day)
        root = Path(self.check.scan.root)
        self.days = (
            saved.remember(root, self.problems, day, self.checked) if remember else saved.load(root)
        )
