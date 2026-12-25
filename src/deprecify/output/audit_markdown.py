"""`deprecify audit` as Markdown, for a pull request's comment or a workflow's summary."""

from __future__ import annotations

from deprecify.audit import Audit, Problem
from deprecify.audit.score import score
from deprecify.output.audit_summary import KIND, moved, notes, summary
from deprecify.output.audit_text import breaks
from deprecify.output.labels import files_line, plural, unmentioned, unread

MARK = {"critical": "🔴", "high": "🟠", "medium": "🟡", "low": "⚪"}
ROWS, TOLD, PLACES = 25, 12, 10  # GitHub takes 65,536 characters in a comment


def _cell(text: str) -> str:
    return unmentioned(text.replace("|", "\\|").replace("\n", " ").replace("<", "&lt;"))


def _code(text: str) -> str:
    """Code in a line of text, also when it has a backtick in it."""
    return f"`{text.replace('`', chr(39))}`"


def _table(problems: list[Problem]) -> list[str]:
    lines = ["", "| | Problem | Type | When | Places |", "|---|---|---|---|---|"]
    lines += [
        f"| {MARK[p.severity]} {p.severity} | {_cell(p.title)} | {KIND[p.kind]} | "
        f"{_cell(p.when)} | {len(p.places)} |"
        for p in problems[:ROWS]
    ]
    return lines + ([f"\nand {len(problems) - ROWS} more."] if len(problems) > ROWS else [])


def _told(problem: Problem) -> list[str]:
    lines = ["", f"<details><summary>{_cell(problem.title)}</summary>", "", _cell(problem.why)]
    lines += [f"\n{_cell(text)}" for text in (breaks(problem),) if text]
    lines += [f"\n**Fix:** {_cell(problem.fix)}"] if problem.fix else []
    lines += [f"\n**Source:** <{problem.source}>"] if problem.source else []
    lines.append("")
    lines += [f"- {_code(f'{p.file}:{p.line}')} {_code(p.what)}" for p in problem.places[:PLACES]]
    if (more := len(problem.places) - PLACES) > 0:
        lines.append(f"- and {more} more")
    return [*lines, "", "</details>"]


def _compared(audit: Audit) -> list[str]:
    new, gone = audit.since.new, audit.since.gone
    if not new and not gone:
        return ["", "**Nothing new.** No problem is added, and none is fixed."]
    lines = ["", f"**{plural(len(new), 'new problem')}, {len(gone)} fixed.**"]
    if new:
        lines += _table(new)
        lines += [line for problem in new[:TOLD] for line in _told(problem)]
    if gone:
        lines += ["", "Fixed: " + ", ".join(_cell(title) for title in gone[:TOLD])]
        lines[-1] += f", and {len(gone) - TOLD} more." if len(gone) > TOLD else "."
    return lines


def render(audit: Audit) -> str:
    scan = audit.check.scan
    read = files_line(scan.files_scanned, scan.languages)
    now, was = score(audit.problems), audit.since.was if audit.since else None
    before = f" (was {was})" if was not in (None, now) else ""
    lines = [f"## Deprecify audit: {now} of 100{before}", ""]
    lines.append(f"{read} read. {summary(audit)}")
    if said := [*notes(audit), *unread(scan.errors)[:1]]:  # not a clean bill of health
        lines += ["", *[f"> ⚠️ {_cell(line)}" for line in said]]
    if audit.since is not None:
        lines += _compared(audit)
        if audit.problems:
            lines += ["", f"<details><summary>All {plural(len(audit.problems), 'problem')}"
                      "</summary>", *_table(audit.problems), "", "</details>"]  # fmt: skip
        return "\n".join(lines) + "\n"
    if told := moved(audit):
        lines += ["", told]
    if audit.problems:
        lines += _table(audit.problems)
        lines += [line for problem in audit.problems[:TOLD] for line in _told(problem)]
    return "\n".join(lines) + "\n"
