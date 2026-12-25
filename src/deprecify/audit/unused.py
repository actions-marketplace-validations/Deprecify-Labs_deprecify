"""Packages that nothing uses, as problems. Taking one out is a small, tested change."""

from __future__ import annotations

from deprecify.audit.parts import part
from deprecify.audit.problem import LOW, UNUSED, Place, Problem
from deprecify.audit.stock import Stock
from deprecify.known_apis import NPM
from deprecify.packages.model import Package


def problems(stock: Stock) -> list[Problem]:
    found = []
    for ecosystem, name in stock.unused:
        files = stock.needed[ecosystem, name]
        copies = stock.inventory.by_name().get((ecosystem, name)) or []
        said = copies[0].name if copies else name
        asks = [Package(ecosystem, said, "", file) for file in files]
        manager = "npm install" if ecosystem == NPM else "every install"
        found.append(Problem(
            id=f"unused:{ecosystem}:{name}", kind=UNUSED, severity=LOW, subject=said,
            title=f"{said} is never used", when="Can go",
            why=f"{files[0]} asks for it, but no file imports it or names it. It still slows down "
                f"{manager}, and it can still bring in a weakness.",
            fix=f"Take {said} out.",
            places=[Place(p.file, stock.lines.of(p), said, part(p.file)) for p in asks],
            package={"ecosystem": ecosystem, "name": said}, remove=True,
        ))  # fmt: skip
    return found
