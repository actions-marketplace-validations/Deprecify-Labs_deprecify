"""One shape for every kind of problem, so the dashboard, the terminal, a report, the GitHub
Action and an assistant all show the same list."""

from __future__ import annotations

import hashlib
from dataclasses import asdict, dataclass, field

CRITICAL, HIGH, MEDIUM, LOW = SEVERITIES = ("critical", "high", "medium", "low")

PARTS = ("code", "examples", "docs", "inside", "dev", "tests")  # what matters most, first

SHUTDOWN, SECURITY, CODE, OUTDATED, LICENCE, UNUSED = KINDS = (
    "shutdown", "security", "code", "outdated", "licence", "unused",
)  # fmt: skip


@dataclass(frozen=True)
class Place:
    file: str  # relative to the scanned folder
    line: int
    what: str = ""  # the call, the model or the package found there
    part: str = "code"  # "code", "tests", "examples" or "docs" (audit/parts.py); for a package
    # also "dev", only for development, and "inside", brought in by another package


@dataclass
class Problem:
    id: str  # stays the same from scan to scan, such as "shutdown:openai-gpt-4-32k"
    kind: str  # one of KINDS
    severity: str  # one of SEVERITIES
    title: str
    subject: str  # the package, service or file it is about
    why: str  # why it matters, in a sentence or two
    when: str = ""  # a few words for the list: "20 days left", "Already off", "Fix ready"
    fix: str = ""  # what fixes it, in words
    source: str = ""  # the page that says so
    places: list[Place] = field(default_factory=list)
    # Will it break? True: `breaks` counts the lines that do (0: no break found). Then None
    # means unknown. False: the question doesn't fit this problem.
    breakable: bool = False
    breaks: int | None = None
    effect: str = ""  # what happens to those lines, and when
    # What Deprecify can change by itself: with recipes, with a model that a person picks
    # {old: [new, ...]}, by moving a package {installed: fixed in}, or by taking it out
    recipes: list[str] = field(default_factory=list)
    options: dict[str, list[str]] = field(default_factory=dict)
    package: dict[str, str] = field(default_factory=dict)  # {"ecosystem", "name"}
    upgrade: dict[str, str] = field(default_factory=dict)
    remove: bool = False
    due: str | None = None  # the date something stops, as 2027-01-14
    details: dict[str, str] = field(default_factory=dict)  # more facts, label -> text
    # The public notices behind it: {"id", "cve", "severity", "title", "date", "url"}
    notices: list[dict] = field(default_factory=list)

    @property
    def part(self) -> str:
        """Where it matters most: the app's own code, if any place is in it."""
        parts = {place.part for place in self.places} or {"code"}
        return next(p for p in PARTS if p in parts)

    @property
    def fixable(self) -> bool:
        return bool(self.recipes or self.options or self.upgrade or self.remove)

    def state(self) -> str:
        """Changes when the problem does: worse, in more files, with another fix or a new
        notice. Lines are left out, so editing the code above a place isn't a change."""
        where = sorted({f"{p.file} {p.what}" for p in self.places})
        notices = sorted(notice["id"] for notice in self.notices)
        told = "\n".join([self.severity, self.fix, *where, *notices])
        return hashlib.sha256(told.encode()).hexdigest()[:12]

    def to_dict(self) -> dict:
        return {**asdict(self), "part": self.part, "state": self.state(),
                "fixable": self.fixable}  # fmt: skip
