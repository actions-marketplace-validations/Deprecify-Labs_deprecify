"""The security list that is on this computer, opened one registry at a time."""

from __future__ import annotations

import io
import json
import zipfile
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path

from deprecify.advisories.data import Book

OLD = 3  # days: after that, people are told how old the list is
MOST = 300_000_000  # bytes one registry's file may unpack to


@dataclass
class SecurityList:
    """The list on this computer; `made` is None when there isn't one."""

    made: datetime | None = None
    counts: dict[str, list[int]] = field(default_factory=dict)  # registry: [known, harmful]
    note: str = ""  # what went wrong with today's download, in words
    _body: bytes = b""
    _books: dict[str, Book] = field(default_factory=dict)

    def book(self, ecosystem: str) -> Book:
        if ecosystem not in self._books:
            with zipfile.ZipFile(io.BytesIO(self._body)) as packed:
                if packed.getinfo(f"{ecosystem}.json").file_size > MOST:
                    raise ValueError(f"the {ecosystem} security list is too big")
                data = json.loads(packed.read(f"{ecosystem}.json"))
            self._books[ecosystem] = Book(ecosystem, data)
        return self._books[ecosystem]

    def age(self, now: datetime | None = None) -> int:
        """Whole days since the list was made."""
        return ((now or datetime.now(UTC)) - self.made).days if self.made else 0

    @property
    def old(self) -> bool:
        return self.age() > OLD


def opened(folder: Path, about: dict, note: str = "") -> SecurityList:
    """The list that `about` (latest.json) describes."""
    made = datetime.fromisoformat(about["made"])
    return SecurityList(made, about["counts"], note, (folder / about["file"]).read_bytes())
