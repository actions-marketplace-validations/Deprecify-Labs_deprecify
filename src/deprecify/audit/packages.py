"""One row for each package, for the ring chart, the graph and the lists; and what each licence
asks for. Empty values are left out: a big repository has thousands of rows."""

from __future__ import annotations

from collections import defaultdict

from deprecify.advisories.versions import in_order
from deprecify.audit.licences import licence
from deprecify.audit.outdated import BEHIND, FAR, NEW, step
from deprecify.audit.problem import SECURITY, Problem
from deprecify.audit.result import Audit
from deprecify.licences import RULES, judge, kind
from deprecify.licences.kinds import ALLOWED, RESULTS
from deprecify.packages.groups import group
from deprecify.packages.model import Package

UNUSED = "unused"


def _health(row: dict, problems: list[Problem]) -> str:
    """The one word that the chart colours it by: the most pressing thing about it."""
    if any(p.kind == SECURITY for p in problems):
        return SECURITY
    if row["result"] not in ("", ALLOWED):
        return "licence" if row["result"] == RESULTS[2] else row["step"] or "licence"
    return UNUSED if row["unused"] else row["step"]


def _step(copies: list[Package], newest: str) -> str:
    said = [step(p.ecosystem, p.version, newest) for p in copies if p.version] if newest else []
    return next((word for word in (FAR, BEHIND, NEW) if word in said), "")


def _row(audit: Audit, at: tuple[str, str], copies: list[Package], about: list[Problem]) -> dict:
    stock, (ecosystem, name) = audit.stock, at
    dev = all(p.dev for p in copies)
    said = [found for p in copies if (found := licence(stock, p))]
    results = [judge(one, audit.choices.licences, ecosystem=ecosystem, dev=dev)[0] for one in said]
    worst = max(range(len(said)), key=lambda i: RESULTS.index(results[i]), default=None)
    row = {
        "id": f"{ecosystem}:{name}", "name": copies[0].name, "ecosystem": ecosystem,
        "versions": in_order(ecosystem, {p.version for p in copies if p.version}),
        "newest": stock.facts.newest.get(at, ""),
        "step": _step(copies, stock.facts.newest.get(at, "")),
        "direct": any(p.direct for p in copies), "dev": dev, "group": group(name),
        "files": len({file for file, _ in stock.usage.places(ecosystem, name)}),
        "file": copies[0].file, "private": not all(p.public for p in copies),
        "licence": said[worst] if said else "", "result": results[worst] if said else "",
        "unused": at in stock.unused, "problems": [p.id for p in about],
    }  # fmt: skip
    row["health"] = _health(row, about)
    return row


def rows(audit: Audit) -> list[dict]:
    """The ones the project chose first, and the most used of them before the rest."""
    named, needs, ids = defaultdict(list), defaultdict(set), {}
    for problem in audit.problems:
        if problem.package:
            named[problem.package["ecosystem"], problem.package["name"]].append(problem)
    mine = {k: v for k, v in audit.packages.by_name().items() if k not in audit.packages.own}
    for at, copies in mine.items():
        ids |= {(p.file, p.id): at for p in copies if p.id}
    for at, copies in mine.items():
        needs[at] = {ids[p.file, n] for p in copies for n in p.requires if (p.file, n) in ids} - {
            at
        }
    found = [
        _row(audit, at, copies, named.get((at[0], copies[0].name), []))
        for at, copies in mine.items()
    ]
    order = sorted(found, key=lambda r: (not r["direct"], r["dev"], -r["files"], r["id"]))
    place = {row["id"]: i for i, row in enumerate(order)}
    for row in order:
        wants = needs[row["ecosystem"], row["id"].partition(":")[2]]
        row["needs"] = sorted(place[f"{ecosystem}:{name}"] for ecosystem, name in wants)
    return [{k: v for k, v in row.items() if v or k in ("files", "direct")} for row in order]


def licence_table(audit: Audit) -> dict:
    """Who uses the app, the project's own rules, and what each licence that was found asks."""
    rules, asks = audit.choices.licences, {}
    said = {found for p in audit.packages.packages if (found := licence(audit.stock, p))}
    for name in sorted(said):
        result, decides = judge(name, rules)
        about = kind(decides)
        asks[name] = {"kind": about.title, "can": about.can, "must": about.must[rules.audience],
                      "result": result, "rule": rules.own.get(name, "")}  # fmt: skip
    return {"audience": rules.audience, "chosen": rules.chosen, "rules": list(RULES), "asks": asks}
