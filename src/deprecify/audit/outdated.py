"""Packages that are far behind their newest version, and language versions whose support has
ended or soon will."""

from __future__ import annotations

from datetime import date

from deprecify.advisories.versions import key, release, small_step
from deprecify.audit.parts import part
from deprecify.audit.problem import HIGH, LOW, MEDIUM, OUTDATED, Place, Problem
from deprecify.audit.stock import Stock
from deprecify.deprecations import CheckReport
from deprecify.packages.upgrade import verdict
from deprecify.runtimes import Runs, runtimes

NEW, BEHIND, FAR = "new", "behind", "far"
SOON, NEAR = 90, 180  # days
MOST = 20  # places


def step(ecosystem: str, have: str, newest: str) -> str:
    """ "far" when the first number has moved, or before 1.0 the second: that is when packages
    say that things may break. "" when one of the versions can't be read."""
    old, new = key(ecosystem, have), key(ecosystem, newest)
    if old is None or new is None:
        return ""
    if old >= new:
        return NEW
    return BEHIND if small_step(ecosystem, have, newest) else FAR


def _main_versions(ecosystem: str, have: str, newest: str) -> str:
    """ ", 2 main versions on", when the numbers can be counted; a year isn't one."""
    old, new = release(ecosystem, have)[0], release(ecosystem, newest)[0]
    ahead = new - old
    if not 0 < ahead < 100:
        return ""
    return f", {ahead} main version{'s' if ahead > 1 else ''} on"


def packages(stock: Stock, report: CheckReport) -> list[Problem]:
    """One for each package that the app asks for itself. The rest follow those."""
    found = []
    for (ecosystem, name), copies in stock.inventory.by_name().items():
        newest = stock.facts.newest.get((ecosystem, name), "")
        mine = [p for p in copies if p.direct and not p.dev and p.version]
        behind = {p.version: p for p in mine if step(ecosystem, p.version, newest) == FAR}
        if not behind or (ecosystem, name) in stock.unused:
            continue
        first, have = mine[0], max(behind, key=lambda v: key(ecosystem, v))
        ahead = _main_versions(ecosystem, have, newest)
        imports = stock.usage.places(ecosystem, name)
        answer = verdict(report, ecosystem, name, [(v, newest) for v in behind], bool(imports))
        places = [Place(f, line, f"import {first.name}", part(f)) for f, line in imports[:MOST]]
        places += [Place(p.file, stock.lines.of(p), f"{p.name} {p.version}", part(p.file))
                   for p in behind.values()]  # fmt: skip
        found.append(Problem(
            id=f"outdated:{ecosystem}:{name}", kind=OUTDATED, severity=LOW,
            title=f"{first.name} is far behind", subject=first.name, when="Far behind",
            why=f"You have {have}, and the newest is {newest}{ahead}. "
                "Old versions get fewer fixes, and each step up gets bigger.",
            fix=f"Upgrade {first.name} to {newest}.", places=places, breakable=True,
            breaks=answer.breaks, effect=answer.effect, recipes=answer.recipes,
            details={"Your version": ", ".join(behind), "Newest": newest},
            package={"ecosystem": ecosystem, "name": first.name},
            upgrade=dict.fromkeys(behind, newest),
        ))  # fmt: skip
    return found


def _runtime(runs: Runs, today: date) -> Problem | None:
    about = runtimes()[runs.language]
    ends = about.ends.get(runs.version)
    if ends is None or (days := (ends - today).days) > NEAR:
        return None
    name, over = f"{about.title} {runs.version}", days < 0
    places = [Place(file, line, name, "dev" if ".github/" in f"/{file}" else part(file))
              for file, line in runs.places[:MOST]]  # fmt: skip
    return Problem(
        id=f"outdated:{runs.language}-{runs.version}", kind=OUTDATED,
        severity=HIGH if over else MEDIUM if days <= SOON else LOW,
        title=f"{name} gets no more security updates" if over else
              f"{name} stops getting security updates soon",
        subject=name, due=ends.isoformat(),
        when="Support ended" if over else "Ends today" if not days else f"{days} days left",
        why="A weakness that is found in it now won't be fixed." if over else
            "After that day, a weakness that is found in it won't be fixed.",
        fix=f"Move to {about.title} {about.newest}.", source=about.source, places=places,
    )  # fmt: skip


def languages(stock: Stock, today: date) -> list[Problem]:
    return [found for runs in stock.runs if (found := _runtime(runs, today))]
