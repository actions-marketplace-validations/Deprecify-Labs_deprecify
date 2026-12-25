"""Where the code imports a package."""

from __future__ import annotations

import tomllib
from collections import defaultdict
from functools import cache
from importlib import resources

from deprecify.advisories.data import normal
from deprecify.known_apis import MAVEN, NPM, PYPI
from deprecify.packages.imports import ImportFinder

# Parts of a Java artifact's name that its packages leave out: stripe-java is com.stripe
_SAID_BY_MANY = {"java", "jdk", "jvm", "core", "api", "sdk", "client", "all", "android", "jre"}


@cache
def _named() -> dict[str, dict[str, list[str]]]:
    raw = (resources.files("deprecify.packages") / "modules.toml").read_text(encoding="utf-8")
    return {
        ecosystem: {name: [said] if isinstance(said, str) else said for name, said in table.items()}
        for ecosystem, table in tomllib.loads(raw).items()
    }


def modules(ecosystem: str, name: str) -> list[str]:
    """The names it can be imported by: known ones, or its own name."""
    if ecosystem == NPM:
        return [name]
    name = normal(ecosystem, name)
    if name in _named()[ecosystem]:
        return _named()[ecosystem][name]
    if ecosystem == MAVEN:
        group, _, artifact = name.partition(":")
        own = [part for part in artifact.split("-") if part not in _SAID_BY_MANY]
        inner = own[1:] if own and group.endswith(own[0]) else []
        return [".".join([group, *inner])]
    plain = name.removeprefix("python-").replace("-", "_")
    return list(dict.fromkeys([name.replace("-", "_"), name.replace("-", "."), plain]))


class Usage:
    """Answers "where is this package imported?" from what an ImportFinder collected."""

    def __init__(self, finder: ImportFinder) -> None:
        self._by_top = defaultdict(list)
        for (ecosystem, module), places in finder.found.items():
            self._by_top[ecosystem, self._top(ecosystem, module)].append((module, places))

    @staticmethod
    def _top(ecosystem: str, module: str) -> str:
        """The first part, in small letters: PIL and pil are the same to this index only."""
        if ecosystem == PYPI:
            return module.partition(".")[0].lower()
        return ".".join(module.split(".")[:2]) if ecosystem == MAVEN else module

    def imports(self, ecosystem: str, wanted: str) -> set[tuple[str, int]]:
        """The places that import this name, or a name under it."""
        found = set()
        for module, places in self._by_top.get((ecosystem, self._top(ecosystem, wanted)), ()):
            same = module.lower() == wanted.lower() if ecosystem == PYPI else module == wanted
            if same or module.lower().startswith(wanted.lower() + "."):
                found.update(places)
        return found

    def places(self, ecosystem: str, name: str) -> list[tuple[str, int]]:
        names = modules(ecosystem, name)
        return sorted(set().union(*(self.imports(ecosystem, wanted) for wanted in names)))
