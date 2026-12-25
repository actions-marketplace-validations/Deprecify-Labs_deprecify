"""`deprecify migrate` as a unified diff with notes, and as JSON."""

from __future__ import annotations

import difflib
import json
from itertools import groupby

from deprecify.migrate import MigrationReport
from deprecify.output.labels import plural, unread
from deprecify.yourcode.keys import mask

HIDDEN = "A key in this diff is hidden, so it can't be used as a patch. Use --apply instead."


def unified(change) -> str:
    lines = difflib.unified_diff(
        change.before.splitlines(keepends=True),
        change.after.splitlines(keepends=True),
        f"a/{change.file}",
        f"b/{change.file}",
    )
    text = mask("".join(lines))
    return text if text.endswith("\n") else text + "\n\\ No newline at end of file\n"


def summary(report: MigrationReport, applied: bool) -> str:
    if not report.changes and not report.notes:
        where = " that could be read" if report.unread else ""
        return f"Nothing to migrate: no recipe applies to the code{where}."
    files = plural(len(report.changes), "file")
    if not applied:
        return f"{files} would change. Run again with --apply to write them."
    if report.skipped:
        return (
            f"Wrote nothing: {', '.join(report.skipped)} changed on disk since it was read, and "
            "the changes only work together. Run again."
        )
    return f"Wrote {plural(len(report.written), 'file')}."


def render(report: MigrationReport, applied: bool = False, extra=(), after: str = "") -> str:
    parts = [f"Migrating {report.root} with {', '.join(report.recipes)}\n"]
    if not applied:
        parts += ["\n" + unified(change) for change in report.changes]
    else:
        parts += [f"  changed {c.file} ({', '.join(c.recipes)})\n" for c in report.changes]
    if report.notes:
        parts.append(f"\nTO CHECK BY HAND ({len(report.notes)})\n")
        ordered = sorted(report.notes, key=lambda n: (n.file, n.line))
        for file, notes in groupby(ordered, key=lambda n: n.file):
            parts.append(f"  {file}\n")
            parts += [f"    {n.line}: {n.message} [{n.recipe}]\n" for n in notes]
    parts += [line + "\n" for line in extra]
    if not applied and any(mask(c.before) != c.before for c in report.changes):
        parts += ["\n", HIDDEN, "\n"]
    if missed := unread(report.unread):
        parts += ["\n", *[line + "\n" for line in missed]]
    closing = summary(report, applied)
    if after:  # verified: an empty report means every change broke a test
        left = "Nothing is left to apply." if not report.changes and not report.notes else closing
        closing = f"{after} {left}"
    return "".join(parts) + "\n" + closing + "\n"


def render_json(report: MigrationReport, verification: dict | None = None) -> str:
    data = {
        "root": report.root,
        "recipes": report.recipes,
        "changes": [
            {"file": c.file, "recipes": c.recipes, "diff": unified(c)} for c in report.changes
        ],
        "notes": [n.__dict__ for n in report.notes],
        "written": report.written,
        "skipped": report.skipped,
        "unread": report.unread,
    }
    if verification is not None:
        data["verification"] = verification
    return json.dumps(data, indent=2) + "\n"
