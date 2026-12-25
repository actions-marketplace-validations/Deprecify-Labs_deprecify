"""What packages put on a computer, kept from one audit to the next: a version never changes."""

from __future__ import annotations

from collections.abc import Callable
from datetime import date

from deprecify.known_apis import NPM, PYPI
from deprecify.registry.contents import Contents, contents
from deprecify.registry.kept import Kept
from deprecify.registry.unpack import BROKEN


class Inside:
    def __init__(self, get: Callable, today: date | None = None) -> None:
        self._get = get
        self._kept = {name: Kept(name, today or date.today()) for name in (PYPI, NPM)}

    def __call__(self, ecosystem: str, name: str, version: str) -> Contents | None:
        """None when nobody can say, so that nothing is concluded from it."""
        kept = self._kept[ecosystem]
        known, found = kept.inside(name, version)
        if known:
            return Contents(tuple(found[0]), tuple(found[1]), found[2]) if found else None
        try:
            found = contents(self._get, ecosystem, name, version)
        except BROKEN:
            return None  # asked again the next time
        said = [found.modules, found.commands, found.plugin] if found else None
        kept.keep_inside(name, version, said)
        return found

    def save(self) -> None:
        for kept in self._kept.values():
            kept.save()
