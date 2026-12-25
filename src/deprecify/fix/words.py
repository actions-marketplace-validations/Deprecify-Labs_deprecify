"""The words that go with a fix: its commit message and the pull request's text."""

from __future__ import annotations

import re
from dataclasses import asdict

from deprecify.audit.problem import Problem
from deprecify.fix.diff import rows
from deprecify.fix.make import Made
from deprecify.fix.tested import BROKEN, Tested
from deprecify.fix.titles import title
from deprecify.migrate import Note
from deprecify.output.labels import unmentioned

MADE_BY = "Made with [Deprecify](https://github.com/Deprecify-Labs/deprecify). Read the change " \
          "before you merge it."  # fmt: skip
SHOWN = 30  # files and notes listed


def message(problems: list[Problem], picked: dict[str, str], tested: Tested) -> str:
    """The commit message."""
    about = [f"- {p.title}" for p in problems[:SHOWN]]
    return "\n".join([title(problems, picked), "", *about, "", tests(tested)]) + "\n"


def tests(tested: Tested) -> str:
    if tested.before and tested.after:
        return f"Tests: {tested.before} before, {tested.after} after. {tested.why}"
    return tested.why if tested.state == BROKEN else f"Not tested. {tested.why}".strip()


def notes(notes: list[Note]) -> list[dict]:
    """One line for each thing to do, however many places it is about."""
    said: dict[str, dict] = {}
    for note in notes:
        first = said.setdefault(note.message, {**asdict(note), "more": -1})
        first["more"] += 1
    return list(said.values())


def description(problems: list[Problem], made: Made, tested: Tested) -> str:
    """The pull request's text, as Markdown."""
    lines = []
    for problem in problems[:SHOWN]:
        source = f" ([source]({problem.source}))" if problem.source else ""
        said = unmentioned(f"**{problem.title}.** {problem.why} {problem.fix}")
        lines.append(re.sub(r"(?<!\.)\.\.(?!\.)", ".", said) + source)  # one full stop, not two
        lines.append("")
    lines += ["### What changed", ""]
    for change in made.report.changes[:SHOWN]:
        counted = rows(change)
        lines.append(f"- `{change.file}`: +{counted['added']} -{counted['removed']}")
    lines += _more(len(made.report.changes))
    lines += ["", "### Tests", "", tests(tested)]
    lines += [f"- Fails now: `{name}`" for name in tested.broke[:SHOWN]]
    todo = [f"- Run `{item['command']}` for `{item['file']}`" for item in made.hand]
    said = notes(made.report.notes)
    for note in said[:SHOWN]:
        more = f" and {note['more']} more" if note["more"] else ""
        todo.append(f"- `{note['file']}:{note['line']}`{more}: {unmentioned(note['message'])}")
    if todo:
        lines += ["", "### To do by hand", "", *todo, *_more(len(said))]
    return "\n".join([*lines, "", "---", MADE_BY]) + "\n"


def _more(count: int) -> list[str]:
    return [f"- and {count - SHOWN} more"] if count > SHOWN else []
