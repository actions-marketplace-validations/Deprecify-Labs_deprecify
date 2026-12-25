"""An audit as JSON. The dashboard reads this and nothing else, so it shows a live scan, a
saved report, an Explore project and the example on the website in the same way."""

from __future__ import annotations

from deprecify import __version__
from deprecify.audit.codemap import tree
from deprecify.audit.history import changes
from deprecify.audit.packages import licence_table, rows
from deprecify.audit.result import Audit
from deprecify.audit.score import LIMIT, cost, points, score
from deprecify.audit.services import deadlines, services
from deprecify.deprecations.freshness import released, stale_note

FORMAT = 1  # raised when a change would stop an older dashboard from reading a report


def _problem(problem) -> dict:
    return {**problem.to_dict(), "cost": cost(problem)}


def _read(audit: Audit) -> dict:
    """What was read, and what couldn't be: "nothing found" is only true of what was read."""
    scan, when = audit.check.scan, released()
    return {
        "files": scan.files_scanned,
        "languages": scan.languages,
        "unread": [*([audit.choices.error] if audit.choices.error else []), *scan.errors],
        "shutdowns": audit.check.checked,
        "shutdowns_from": when.isoformat() if when else "",
        "stale": stale_note() or "",
        "packages": len({(p.key, p.version) for p in audit.packages.packages}),
        "unpinned": len({p.key for p in audit.packages.packages if not p.version}),
        "security": _security(audit),
        "lookups": audit.stock.facts.note,
        "whole": audit.stock.whole,
    }


def _security(audit: Audit) -> dict:
    """How old the security list is: "nothing known" is only true on the day it was made."""
    known = audit.security
    return {
        "made": known.made.isoformat(timespec="seconds") if known.made else "",
        "entries": sum(sum(numbers) for numbers in known.counts.values()),
        "old": known.old,
        "note": known.note,
    }


def to_dict(audit: Audit) -> dict:
    return {
        "format": FORMAT,
        "deprecify": __version__,
        "repo": audit.repo,
        "scanned": audit.scanned.isoformat(timespec="seconds"),
        "as_of": audit.check.as_of.isoformat(),
        "score": {
            "now": score(audit.problems),
            "points": round(points(audit.problems), 2),
            "limits": LIMIT,
        },
        "checked": list(audit.checked),
        "problems": [_problem(p) for p in audit.problems],
        "ignored": [
            {
                **_problem(problem),
                "reason": item.reason,
                "until": item.until.isoformat() if item.until else "",
            }
            for problem, item in audit.ignored
        ],
        "services": services(audit.check, audit.problems),
        "deadlines": deadlines(audit.problems),
        "packages": rows(audit),
        "licences": licence_table(audit),
        "map": tree(audit.lines),
        "skip": audit.choices.skip,
        "read": _read(audit),
        "days": changes(audit.days),
    }
