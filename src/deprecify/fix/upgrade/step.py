"""One package to move or to take out."""

from __future__ import annotations

from dataclasses import dataclass, field

from deprecify.advisories.data import normal
from deprecify.advisories.versions import key, release
from deprecify.audit.problem import Problem


@dataclass
class Step:
    ecosystem: str
    name: str
    fixes: dict[str, str] = field(default_factory=dict)  # the version installed -> a good one
    remove: bool = False

    @property
    def key(self) -> tuple[str, str]:
        return self.ecosystem, normal(self.ecosystem, self.name)

    def _sorted(self) -> list[str]:
        known = {to for to in self.fixes.values() if key(self.ecosystem, to) is not None}
        return sorted(known, key=lambda to: key(self.ecosystem, to))

    @property
    def highest(self) -> str:
        return (self._sorted() or [""])[-1]

    def to(self, asked: str) -> str:
        """The good version closest to what a manifest asks for: with both 1.x and 2.x
        installed, a manifest that asks for 1.x stays on 1.x when 1.x has a fix."""
        base = release(self.ecosystem, asked.lstrip("^~<>=! "))
        above = [to for to in self._sorted() if release(self.ecosystem, to) >= base]
        return above[0] if above else self.highest


def steps(problems: list[Problem]) -> list[Step]:
    """What these problems need, once for each package."""
    found: dict[tuple[str, str], Step] = {}
    for problem in problems:
        if not (problem.package and (problem.upgrade or problem.remove)):
            continue
        new = Step(problem.package["ecosystem"], problem.package["name"], {}, problem.remove)
        step = found.setdefault(new.key, new)
        step.remove |= problem.remove
        for have, to in problem.upgrade.items():
            step.fixes[have] = _higher(step.ecosystem, to, step.fixes.get(have, ""))
    return list(found.values())


def _higher(ecosystem: str, one: str, other: str) -> str:
    a, b = key(ecosystem, one), key(ecosystem, other)
    return one if b is None or (a is not None and a > b) else other
