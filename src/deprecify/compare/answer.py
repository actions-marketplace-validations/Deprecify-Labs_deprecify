"""Compare two versions of a package, by the names this code uses."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

from deprecify.compare.java import jar
from deprecify.compare.python import Wheel
from deprecify.compare.scripts import tarball
from deprecify.compare.uses import uses
from deprecify.known_apis import MAVEN, NPM, PYPI
from deprecify.packages.used import Usage
from deprecify.registry import web
from deprecify.registry.archive import wheel
from deprecify.registry.contents import contents
from deprecify.registry.unpack import BROKEN

MOST = 20  # places shown for each name


@dataclass
class Compared:
    have: str
    to: str
    looked: int = 0  # names of the package that the code uses, found in the old version
    gone: list[dict] = field(default_factory=list)  # {"name", "places": [{"file", "line"}]}
    why: str = ""  # why there is no answer

    @property
    def lines(self) -> int:
        return len({(p["file"], p["line"]) for one in self.gone for p in one["places"]})


def _offers(get: Callable, ecosystem: str, name: str, version: str):
    if ecosystem == PYPI:
        archive = wheel(get, name, version)
        return Wheel(archive) if archive else None
    return tarball(get, name, version) if ecosystem == NPM else jar(get, name, version)


def _modules(get: Callable, ecosystem: str, name: str, version: str) -> tuple[str, ...]:
    if ecosystem != PYPI:
        return (name,)
    inside = contents(get, ecosystem, name, version)
    return inside.modules if inside else ()


def compare(
    root: Path, usage: Usage, ecosystem: str, name: str, have: str, to: str,
    get: Callable = web.get,
) -> Compared:  # fmt: skip
    answer = Compared(have, to)
    try:
        modules = _modules(get, ecosystem, name, have)
        places = (usage.places(ecosystem, name) if ecosystem == MAVEN else
                  sorted({at for m in modules for at in usage.imports(ecosystem, m)}))  # fmt: skip
        files = list(dict.fromkeys(file for file, _ in places))
        used = uses(root, ecosystem, modules, files) if files else {}
        if not used:
            answer.why = "No name of this package was found in your code."
            return answer
        old, new = (_offers(get, ecosystem, name, version) for version in (have, to))
        if old is None or new is None:
            answer.why = "One of the two versions can't be read without building it."
            return answer
        for one, at in sorted(used.items()):
            if not old.has(one):
                continue  # not in the old one either, or nobody knows: it says nothing
            answer.looked += 1
            if new.has(one) is False:
                shown = [{"file": f, "line": line} for f, line in dict.fromkeys(at[:MOST])]
                answer.gone.append({"name": one, "places": shown})
    except BROKEN as exc:
        answer.why = f"The two versions couldn't be compared: {str(exc) or exc.__class__.__name__}."
    if not answer.looked and not answer.why:
        answer.why = "The old version doesn't say which names it offers."
    return answer
