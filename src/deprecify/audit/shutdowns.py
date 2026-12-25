"""Deprecations as problems: what stops working, when, and which lines call it."""

from __future__ import annotations

from datetime import date

from deprecify.audit.parts import part
from deprecify.audit.problem import CRITICAL, HIGH, LOW, MEDIUM, SHUTDOWN, Place, Problem
from deprecify.audit.replacement import fix, options, recipes
from deprecify.audit.shutdown_words import effect, removal, when, why
from deprecify.deprecations import CheckReport, Finding, KnowledgeBase, bucket
from deprecify.deprecations.deadlines import DAYS_30, DAYS_90, LATER, NO_DATE, OVERDUE
from deprecify.known_apis import PROVIDER_INFO
from deprecify.output.labels import pinned_lines

_BY_DATE = {OVERDUE: CRITICAL, DAYS_30: CRITICAL, DAYS_90: HIGH, LATER: MEDIUM, NO_DATE: LOW}
_SUPPORT = {OVERDUE: HIGH, DAYS_30: HIGH, DAYS_90: MEDIUM, LATER: LOW, NO_DATE: LOW}


def severity(finding: Finding, as_of: date) -> str:
    entry = finding.deprecation
    if entry.kind == "removal":
        return removal(finding)
    return (_SUPPORT if entry.kind == "end-of-support" else _BY_DATE)[bucket(entry, as_of)]


def problem(finding: Finding, as_of: date, knowledge_base: KnowledgeBase) -> Problem:
    entry = finding.deprecation
    places = [Place(s.file, s.line, s.symbol, part(s.file)) for s in finding.sites]
    stops = entry.kind != "end-of-support" and any(s.kind != "dependency" for s in finding.sites)
    lines = {(s.file, s.line) for s in finding.sites if s.kind != "import"}
    return Problem(
        id=f"shutdown:{entry.id}", kind=SHUTDOWN, severity=severity(finding, as_of),
        title=entry.title, subject=PROVIDER_INFO[entry.provider].title,
        why=why(finding, as_of), when=when(finding, as_of),
        fix=fix(finding, knowledge_base),
        source=entry.source, places=places, breakable=stops,
        breaks=len(lines or {(s.file, s.line) for s in finding.sites}) if stops else None,
        effect=effect(finding, as_of) if stops else "",
        recipes=recipes(finding), options=options(finding, knowledge_base),
        due=entry.sunset.isoformat() if entry.sunset else None,
        details={"Your version": "; ".join(pinned_lines(finding)).replace("Your version: ", "")}
        if finding.pinned else {},
    )  # fmt: skip


def problems(report: CheckReport, knowledge_base: KnowledgeBase) -> list[Problem]:
    return [problem(finding, report.as_of, knowledge_base) for finding in report.findings]
