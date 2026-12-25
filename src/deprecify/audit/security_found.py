"""Compare the copies of one package with everything known about it."""

from __future__ import annotations

from dataclasses import dataclass

from deprecify.advisories import Advisory, affecting, lowest_fix
from deprecify.audit.problem import MEDIUM, SEVERITIES
from deprecify.packages.model import Package


@dataclass
class Found:
    """One package, each version of it that has a known problem, and what those are."""

    packages: list[Package]
    notices: list[Advisory]  # the most serious first
    fixes: dict[str, str]  # version -> the one to move to, or "" when none is better
    left: list[Advisory]  # what stays open after that

    @property
    def harmful(self) -> bool:
        return any(notice.harmful for notice in self.notices)


def _rank(notice: Advisory) -> tuple:
    return (not notice.harmful, SEVERITIES.index(notice.severity or MEDIUM), notice.id)


def look(copies: list[Package], about: list[Advisory]) -> Found | None:
    hits: dict[str, Advisory] = {}
    packages, fixes, left = [], {}, {}
    whole = {a.id for a in about if a.harmful and not a.ranges and not a.versions}
    for package in copies:
        # A private package may share its name with a harmful public one: that isn't it.
        known = [a for a in about if package.public or a.id not in whole]
        found = affecting(known, package.ecosystem, package.version)
        if found:
            packages.append(package)
            hits |= {a.id: a for a in found}
            fixes[package.version], still = lowest_fix(known, package.ecosystem, package.version)
            left |= {a.id: a for a in still}
    if not packages:
        return None
    return Found(
        packages, sorted(hits.values(), key=_rank), fixes, sorted(left.values(), key=_rank)
    )
