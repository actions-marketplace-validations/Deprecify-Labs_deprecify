"""Licences that ask for something you may not want to give, one problem for each licence: the
answer is the same for every package that has it."""

from __future__ import annotations

from collections import defaultdict

from deprecify.audit.problem import HIGH, LICENCE, LOW, Place, Problem
from deprecify.audit.stock import Stock
from deprecify.licences import UNKNOWN, Rules, judge, kind
from deprecify.licences.kinds import ALLOWED, CONFLICT
from deprecify.packages.model import Package

MOST = 30  # places
SHOWN = 6  # package names in a sentence


def licence(stock: Stock, package: Package) -> str | None:
    """Its licence; "Unknown" when the package doesn't say; None when nobody was asked."""
    if about := stock.facts.of(package):
        return about.licence or UNKNOWN
    return UNKNOWN if (*package.key, package.version) in stock.facts.missing else None


def by_licence(stock: Stock) -> dict[str, list[Package]]:
    found = defaultdict(list)
    for package in stock.inventory.packages:
        if package.key not in stock.inventory.own and (said := licence(stock, package)):
            found[said].append(package)
    return found


def _names(packages: list[Package]) -> str:
    names = list(dict.fromkeys(p.name for p in packages))
    more = f" and {len(names) - SHOWN} more" if len(names) > SHOWN else ""
    return ", ".join(names[:SHOWN]) + more


def _problem(stock: Stock, said: str, decides: str, packages: list[Package], rules: Rules,
             conflict: bool) -> Problem:  # fmt: skip
    about, count = kind(decides), len({p.key for p in packages})
    many = "1 package has" if count == 1 else f"{count} packages have"
    title = (
        f"{many} no licence that we could read" if said == UNKNOWN else f"{many} the licence {said}"
    )
    ways = [stock.ways.to(p) for p in packages]
    tops = list(dict.fromkeys(way[0].name for way in ways if len(way) > 1))
    blocked = rules.own.get(said) or rules.own.get(decides)
    why = (
        f"Your own rule says to {blocked} it."
        if blocked
        else f"{about.title}. {about.must[rules.audience]}"
    )
    return Problem(
        id=f"licence:{said}", kind=LICENCE, severity=HIGH if conflict else LOW,
        title=title, subject=said, why=why, when="Conflict" if conflict else "Needs a look",
        fix="Use another package, ask its owner for other terms, or set your own rule for this "
            "licence. This is a guide, not legal advice.",
        places=[Place(p.file, stock.lines.of(p), f"{p.name} {p.version}".strip())
                for p in packages[:MOST]],
        details={"Packages": _names(packages), "Brought in by": ", ".join(tops[:SHOWN])}
                if tops else {"Packages": _names(packages)},
    )  # fmt: skip


def problems(stock: Stock, rules: Rules) -> list[Problem]:
    found = []
    for said, packages in by_licence(stock).items():
        results = defaultdict(list)
        for package in packages:
            result, decides = judge(said, rules, ecosystem=package.ecosystem, dev=package.dev)
            results[result].append((package, decides))
        worst = results.get(CONFLICT) or [
            x for r, xs in results.items() if r != ALLOWED for x in xs
        ]
        if worst:
            found.append(_problem(stock, said, worst[0][1], [p for p, _ in worst], rules,
                                  CONFLICT in results))  # fmt: skip
    return found
