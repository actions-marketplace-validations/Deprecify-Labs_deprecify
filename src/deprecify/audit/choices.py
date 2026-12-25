"""`deprecify.toml`: what a project has decided, kept in the repository so a team shares it.

    skip = ["tests/fixtures"]          # folders and files no scan should read

    [[ignore]]
    problem = "shutdown:openai-gpt-4"  # the problem's id
    reason = "We only use it in an old demo"
    until = 2027-03-25                 # or: unless = "3fa9c1d20b7e", until the problem changes

    [licences]
    audience = "website"               # who uses the app: "team", "website" or "install"
    allow = ["MPL-2.0"]                # your own rule for a licence: allow, review or block

The dashboard writes it, and people may too, so an edit (audit/choices_edit.py) changes only
its own lines and leaves comments and order alone.
"""

from __future__ import annotations

import tomllib
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

from deprecify.audit.problem import Problem
from deprecify.licences.rules import Rules, read_rules

FILE = "deprecify.toml"


@dataclass(frozen=True)
class Ignore:
    problem: str
    reason: str = ""
    until: date | None = None
    unless: str = ""  # Problem.state() when it was ignored: it's back once that changes
    title: str = ""  # for people who read the file

    def covers(self, problem: Problem, today: date) -> bool:
        if self.until is not None and today >= self.until:
            return False
        return not self.unless or self.unless == problem.state()


@dataclass
class Choices:
    skip: list[str] = field(default_factory=list)
    ignore: list[Ignore] = field(default_factory=list)
    licences: Rules = field(default_factory=Rules)
    error: str = ""  # why the file couldn't be read: shown, and nothing in it is used

    def split(self, problems: list[Problem], today: date) -> tuple[list, list]:
        """(the problems to show, those ignored as (problem, ignore))."""
        by_id = {item.problem: item for item in self.ignore}
        shown, hidden = [], []
        for problem in problems:
            item = by_id.get(problem.id)
            if item is not None and item.covers(problem, today):
                hidden.append((problem, item))
            else:
                shown.append(problem)
        return shown, hidden


def _ignore(raw: object) -> Ignore:
    if not isinstance(raw, dict) or not isinstance(raw.get("problem"), str):
        raise ValueError('every [[ignore]] needs problem = "..."')
    until = raw.get("until")
    if until is not None and type(until) is not date:
        raise ValueError(f"until must be a date such as 2027-03-25, not {until!r}")
    said = {k: str(raw.get(k, "")) for k in ("reason", "unless", "title")}
    return Ignore(raw["problem"], until=until, **said)


def parse(text: str) -> Choices:
    data = tomllib.loads(text)
    skip = data.get("skip", [])
    if not isinstance(skip, list) or not all(isinstance(item, str) for item in skip):
        raise ValueError('skip must be a list such as ["tests/fixtures"]')
    ignore = [_ignore(raw) for raw in data.get("ignore", [])]
    return Choices(skip, ignore, read_rules(data.get("licences", {})))


def read(root: Path) -> Choices:
    """The project's choices; none when there is no file, and an `error` when it's not valid."""
    try:
        return parse((root / FILE).read_text(encoding="utf-8-sig"))
    except FileNotFoundError:
        return Choices()
    except (OSError, ValueError, AttributeError, TypeError) as exc:  # TOMLDecodeError too
        return Choices(error=f"{FILE} isn't used: {exc}")
