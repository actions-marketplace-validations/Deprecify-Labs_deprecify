"""What the code talks to: one row per service and language, and every date in order."""

from __future__ import annotations

from collections import Counter

from deprecify.audit.parts import part
from deprecify.audit.problem import SEVERITIES, Problem
from deprecify.deprecations import CheckReport
from deprecify.deprecations.versions import pinned
from deprecify.known_apis import PROVIDER_INFO
from deprecify.models import ApiUsage
from deprecify.output.labels import LANGUAGE, requirement

SHOWN = 6  # names listed for each service
MOST = 300  # places kept for each: a cookbook can have thousands


def _uses(usage: ApiUsage) -> list[str]:
    """The calls it makes, the most used first; imports only when there is nothing else."""
    calls = [s.symbol for s in usage.call_sites if s.kind != "import"]
    names = calls or [s.symbol for s in usage.call_sites]
    return [name for name, _ in Counter(names).most_common(SHOWN)]


def _row(usage: ApiUsage, by_id: dict[str, Problem], report: CheckReport) -> dict:
    found = [
        by_id[f"shutdown:{f.deprecation.id}"] for f in report.findings
        if f.deprecation.provider == usage.provider and usage.ecosystem in f.ecosystems
        and f"shutdown:{f.deprecation.id}" in by_id
    ]  # fmt: skip
    pin, info = pinned(usage), PROVIDER_INFO[usage.provider]
    due = sorted(p.due for p in found if p.due and p.due >= report.as_of.isoformat())
    return {
        "id": f"{usage.ecosystem}:{usage.provider}",
        "service": info.title,
        "used_for": info.category,
        "language": LANGUAGE.get(usage.ecosystem, usage.ecosystem),
        "package": usage.package,
        "declared": requirement(usage.declared) if usage.declared else "",
        "version": pin[1] if pin else "",
        "uses": _uses(usage),
        "count": len(usage.call_sites),
        "places": [
            {"file": s.file, "line": s.line, "what": s.symbol, "part": part(s.file)}
            for s in usage.call_sites[:MOST]
        ],
        "problems": [p.id for p in found],
        "worst": min((p.severity for p in found), key=SEVERITIES.index, default=""),
        "next": due[0] if due else "",
        "notices": info.changelog,
    }


def services(report: CheckReport, problems: list[Problem]) -> list[dict]:
    """The most serious first, then the most used."""
    by_id = {p.id: p for p in problems}
    rows = [_row(usage, by_id, report) for usage in report.scan.apis]
    rank = [*SEVERITIES, ""]
    return sorted(rows, key=lambda r: (rank.index(r["worst"]), -r["count"], r["service"]))


def deadlines(problems: list[Problem]) -> list[dict]:
    """Every problem with a date, the earliest first."""
    dated = sorted((p for p in problems if p.due), key=lambda p: (p.due, p.id))
    return [
        {"date": p.due, "problem": p.id, "title": p.title, "service": p.subject,
         "severity": p.severity} for p in dated
    ]  # fmt: skip
