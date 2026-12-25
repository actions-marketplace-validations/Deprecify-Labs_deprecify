"""A shutdown in plain words: when it happens, why it matters, and what happens to the code."""

from __future__ import annotations

from datetime import date

from deprecify.audit.problem import CRITICAL, HIGH, MEDIUM
from deprecify.deprecations import Finding, days_left
from deprecify.deprecations.versions import key, status


def removal(finding: Finding) -> str:
    """An SDK release removed it, so what counts is the version this project installs."""
    entry, worst = finding.deprecation, []
    for ecosystem in finding.ecosystems:
        gone = key(entry.removed_in.get(ecosystem, ""))
        pin = finding.pinned.get(ecosystem)
        have = key(pin[1]) if pin else None
        if gone is None or have is None:
            worst.append(HIGH)  # nothing pinned: a fresh install gets the version without it
        else:
            worst.append(CRITICAL if have >= gone else MEDIUM)
    return min(worst, key=(CRITICAL, HIGH, MEDIUM).index, default=HIGH)


def when(finding: Finding, as_of: date) -> str:
    entry, days = finding.deprecation, days_left(finding.deprecation, as_of)
    if entry.kind == "removal":
        return "Fails now" if removal(finding) == CRITICAL else "Breaks on upgrade"
    if days is None:
        return "No date yet"
    if days <= 0:
        return "No more fixes" if entry.kind == "end-of-support" else "Already off"
    return f"{days} day{'' if days == 1 else 's'} left"


def effect(finding: Finding, as_of: date) -> str:
    """What happens to the lines that use it."""
    return {
        "Already off": "Calls to it fail.",
        "Fails now": "Calls to it fail.",
        "Breaks on upgrade": "That works with the version you pin, and fails once you upgrade.",
        "No date yet": "That still works. No end date has been announced.",
    }.get(when(finding, as_of), "That works until the day it goes.")


def why(finding: Finding, as_of: date) -> str:
    entry, days = finding.deprecation, days_left(finding.deprecation, as_of)
    day = f"{entry.sunset.day} {entry.sunset:%B %Y}" if entry.sunset else ""
    if entry.kind == "removal":
        told = [status(entry.removed_in[eco], pin[1]) for eco, pin in sorted(finding.pinned.items())
                if eco in entry.removed_in]  # fmt: skip
        said = f"This call {told[0]}." if told and told[0].startswith("works") else (
            "This code fails with the version you use." if told else
            "No version is pinned, so a new install gets one without it.")  # fmt: skip
    elif days is None:
        said = "It's deprecated. No end date has been announced yet."
    elif entry.kind == "end-of-support":
        said = f"No more fixes {'since' if days <= 0 else 'after'} {day}, not even for security."
    else:
        said = f"These calls stopped working on {day}." if days <= 0 else (
            f"After {day}, these calls stop working.")  # fmt: skip
    return f"{said} {entry.notes}".strip()
