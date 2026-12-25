"""`deprecify audit` as plain text: the score, then every problem, the most urgent first."""

from __future__ import annotations

from deprecify.audit import SEVERITIES, Audit, Problem
from deprecify.audit.score import score
from deprecify.output.audit_summary import KIND, moved, notes, summary
from deprecify.output.labels import files_line, plural, unread

ICON = {"critical": "✖", "high": "▲", "medium": "△", "low": "○"}
PART = {
    "tests": "only in tests", "examples": "only in examples", "docs": "only in docs",
    "dev": "only for development", "inside": "brought in by another package",
}  # fmt: skip
NOTICES = 3


def breaks(problem: Problem) -> str:
    """The answer to "will it break?", in words, or "" when the question doesn't fit."""
    if not problem.breakable:
        return ""
    if problem.breaks is None:
        return f"Will it break? Unknown. {problem.effect}".strip()
    if problem.breaks == 0:
        return f"No break found. {problem.effect}".strip()
    using = "line uses" if problem.breaks == 1 else "lines use"
    return f"{problem.breaks} {using} it. {problem.effect}".strip()


def block(problem: Problem, show_places: int) -> list[str]:
    facts = [KIND[problem.kind], problem.subject, problem.when, PART.get(problem.part, "")]
    lines = [
        f"  {ICON[problem.severity]} {problem.title}",
        f"    {' · '.join(filter(None, facts))}",
    ]
    lines += [f"    {text}" for text in (problem.why, breaks(problem), problem.fix) if text]
    lines += [f"    {name}: {text}" for name, text in problem.details.items()]
    if problem.notices:
        names = [n["cve"] or n["id"] for n in problem.notices]
        more = f" and {len(names) - NOTICES} more" if len(names) > NOTICES else ""
        lines.append(f"    Known as: {', '.join(names[:NOTICES])}{more}")
    if problem.source:
        lines.append(f"    Source: {problem.source}")
    lines += [f"      {p.file}:{p.line}  {p.what}" for p in problem.places[:show_places]]
    if (hidden := len(problem.places) - show_places) > 0:
        lines.append(f"      … and {hidden} more (use --all to show)")
    return lines


def render(audit: Audit, show_places: int = 5) -> str:
    scan = audit.check.scan
    lines = [f"Read {files_line(scan.files_scanned, scan.languages)} in {scan.root}", ""]
    lines.append(f"Health score: {score(audit.problems)} of 100. {moved(audit)}".rstrip())
    for severity in SEVERITIES:
        group = [p for p in audit.problems if p.severity == severity]
        if group:
            lines += ["", f"{severity.upper()} ({len(group)})"]
            lines += [line for problem in group for line in block(problem, show_places)]
    lines += ["", summary(audit)]
    if audit.ignored:
        lines.append(f"{plural(len(audit.ignored), 'problem')} ignored in deprecify.toml.")
    lines += notes(audit)
    if missed := unread(scan.errors):
        lines += ["", *missed]
    return "\n".join(lines) + "\n"
