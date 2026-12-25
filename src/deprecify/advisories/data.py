"""The security list: one zip with a JSON file for each registry.

    {"known":   {"pyyaml": [[id, cve, severity, title, published, ranges, versions], ...]},
     "harmful": {"some-name": [id, ranges, versions]}}

A range is [introduced, fixed, last_affected], with "" for what isn't said. `versions` names
the affected ones that no range covers. A harmful package has [] for both when all of it is.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from deprecify.known_apis import PYPI

FORMAT = 1
SITE = "https://osv.dev/vulnerability/"


@dataclass(frozen=True)
class Advisory:
    id: str
    cve: str
    severity: str  # "critical", "high", "medium", "low", or "" when nobody has rated it
    title: str
    published: str  # 2026-06-17
    ranges: tuple[tuple[str, str, str], ...]
    versions: tuple[str, ...]
    harmful: bool = False

    @property
    def url(self) -> str:
        return SITE + self.id


def normal(ecosystem: str, name: str) -> str:
    """One spelling for each package: PyPI treats Foo_Bar and foo-bar as the same."""
    return re.sub(r"[-_.]+", "-", name).lower() if ecosystem == PYPI else name


class Book:
    """One registry's part of the list."""

    def __init__(self, ecosystem: str, data: dict) -> None:
        self.ecosystem, self._data = ecosystem, data

    def names(self) -> set[str]:
        return {*self._data["known"], *self._data["harmful"]}

    def about(self, name: str) -> list[Advisory]:
        """Everything known about a package, at any version."""
        name, found = normal(self.ecosystem, name), []
        if entry := self._data["harmful"].get(name):
            id, ranges, versions = entry
            found.append(Advisory(f"MAL-{id}", "", "critical", "A harmful package", "",
                                  _ranges(ranges), tuple(versions), harmful=True))  # fmt: skip
        for id, cve, severity, title, published, ranges, versions in self._data["known"].get(
            name, ()
        ):
            found.append(
                Advisory(id, cve, severity, title, published, _ranges(ranges), tuple(versions))
            )
        return found


def _ranges(raw: list) -> tuple:
    return tuple((introduced, fixed, last) for introduced, fixed, last in raw)
