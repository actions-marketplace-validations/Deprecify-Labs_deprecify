"""Known security problems and harmful packages: one problem for each package, because one
upgrade usually fixes all that is known about it."""

from __future__ import annotations

from deprecify.advisories import Advisory, SecurityList
from deprecify.audit.parts import part
from deprecify.audit.problem import CRITICAL, MEDIUM, SECURITY, Place, Problem
from deprecify.audit.security_found import Found, look
from deprecify.audit.security_words import fix, named, title, when, why
from deprecify.audit.stock import Stock
from deprecify.deprecations import CheckReport
from deprecify.packages.model import Package
from deprecify.packages.upgrade import verdict

MOST = 30  # imports kept for each package, and lines of lockfiles


def _notice(advisory: Advisory) -> dict:
    return {"id": advisory.id, "cve": advisory.cve, "severity": advisory.severity,
            "title": advisory.title, "date": advisory.published, "url": advisory.url}  # fmt: skip


def _problem(found: Found, imports: list, stock: Stock, report: CheckReport) -> Problem:
    first = found.packages[0]
    steps = [(have, to) for have, to in found.fixes.items() if to]
    step = None
    if steps and not found.harmful:
        step = verdict(report, first.ecosystem, first.name, steps, bool(imports))
    all_ways = [stock.ways.to(package) for package in found.packages]
    way = min(all_ways, key=len)
    places = [
        Place(file, line, f"import {first.name}", part(file)) for file, line in imports[:MOST]
    ]
    for package, path in list(zip(found.packages, all_ways, strict=True))[:MOST]:
        what = f"{first.name} {package.version}".strip()
        where = "code" if found.harmful else _part(package, len(path) > 1)
        places.append(Place(package.file, stock.lines.of(package), what, where))
    details = {
        "Your version": ", ".join(v or "not pinned" for v in found.fixes),
        "Fixed in": ", ".join(dict.fromkeys(to for _, to in steps)) or "no version yet",
        "Still open there": named(found.left) if steps else "",
        "Used in your code": _used(imports),
        "Brought in by": " → ".join(p.name for p in way[:-1]),
    }
    return Problem(
        id=f"security:{first.ecosystem}:{first.key[1]}", kind=SECURITY,
        severity=CRITICAL if found.harmful else found.notices[0].severity or MEDIUM,
        title=title(found), subject=first.name, why=why(found),
        when=when(found),
        fix=fix(found), source=found.notices[0].url, places=places,
        breakable=step is not None, breaks=step.breaks if step else None,
        effect=step.effect if step else "", recipes=step.recipes if step else [],
        details={name: text for name, text in details.items() if text},
        notices=[_notice(a) for a in found.notices],
        package={"ecosystem": first.ecosystem, "name": first.name}, upgrade=dict(steps),
        remove=found.harmful and not steps,
    )  # fmt: skip


def _used(imports: list) -> str:
    files = len({file for file, _ in imports})
    if not files:
        return "No import found"
    return "1 file imports it" if files == 1 else f"{files} files import it"


def _part(package: Package, inside: bool) -> str:
    where = part(package.file)
    return where if where != "code" else "dev" if package.dev else "inside" if inside else "code"


def problems(stock: Stock, known: SecurityList, report: CheckReport) -> list[Problem]:
    packages, found = stock.inventory, []
    for (ecosystem, name), copies in packages.by_name().items():
        about = known.book(ecosystem).about(name) if (ecosystem, name) not in packages.own else []
        if about and (hit := look(copies, about)):
            found.append(_problem(hit, stock.usage.places(ecosystem, name), stock, report))
    return found
