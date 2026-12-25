"""The choices of a project, changed from the page and saved in its deprecify.toml."""

from __future__ import annotations

from datetime import date, timedelta

from deprecify.audit.choices import Ignore
from deprecify.audit.choices_edit import (
    save,
    with_ignore,
    with_licences,
    with_skip,
    without_ignore,
)
from deprecify.licences import AUDIENCES, RULES
from deprecify.ui.state import State

DAYS = (30, 90)
MAX_REASON, MAX_PATTERNS, MAX_PATTERN = 300, 100, 200


def _usable(choices) -> None:
    if choices.error:
        raise ValueError(f"{choices.error}. Correct the file first")


def ignore(state: State, body: dict) -> None:
    problem, days = state.problem(str(body.get("problem", ""))), body.get("days")
    reason = str(body.get("reason", "")).strip()[:MAX_REASON]
    if problem is None:
        raise ValueError("there is no problem with that id in the last scan")
    if days is not None and days not in DAYS:
        raise ValueError(f"days must be one of {DAYS}, or left out")
    until = date.today() + timedelta(days=days) if days else None
    item = Ignore(problem.id, reason, until, "" if days else problem.state(), problem.title)
    choices = state.choices()
    _usable(choices)
    choices.ignore = [i for i in choices.ignore if i.problem != problem.id] + [item]
    save(state.root, choices, lambda text: with_ignore(text, item))


def unignore(state: State, body: dict) -> None:
    choices, wanted = state.choices(), str(body.get("problem", ""))
    _usable(choices)
    choices.ignore = [i for i in choices.ignore if i.problem != wanted]
    save(state.root, choices, lambda text: without_ignore(text, wanted))


def skip(state: State, body: dict) -> None:
    skip = body.get("skip")
    if not isinstance(skip, list) or len(skip) > MAX_PATTERNS:
        raise ValueError(f"skip: a list of up to {MAX_PATTERNS} folders")
    if not all(isinstance(p, str) and 0 < len(p.strip()) <= MAX_PATTERN for p in skip):
        raise ValueError(f"each folder must be 1 to {MAX_PATTERN} characters")
    choices = state.choices()
    _usable(choices)
    choices.skip = [p.strip().rstrip("/") for p in skip]
    save(state.root, choices, lambda text: with_skip(text, choices.skip))


def licences(state: State, body: dict) -> None:
    """Who uses the app, or the project's own rule for one licence ("" for none)."""
    choices = state.choices()
    _usable(choices)
    rules, rule = choices.licences, body.get("rule")
    if "audience" in body:
        if body["audience"] not in AUDIENCES:
            raise ValueError(f"audience must be one of {', '.join(AUDIENCES)}")
        rules.audience, rules.chosen = body["audience"], True
    if rule is not None:
        name = str(body.get("licence", "")).strip()
        if rule not in ("", *RULES) or not 0 < len(name) <= MAX_PATTERN:
            raise ValueError(f"rule must be one of {', '.join(RULES)}, or empty")
        rules.own.pop(name, None)
        rules.own |= {name: rule} if rule else {}
    save(state.root, choices, lambda text: with_licences(text, rules))
