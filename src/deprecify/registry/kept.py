"""Answers from before. What a version says never changes, so it's asked once. Which one is the
newest is asked again the next day."""

from __future__ import annotations

import json
import threading
from contextlib import suppress
from datetime import date, timedelta
from pathlib import Path

from deprecify.places import data_folder, write_whole
from deprecify.registry.model import About

FORMAT = 1
AGAIN = timedelta(days=30)  # when a registry didn't know a package, ask again after this
PARTS = ("about", "inside", "newest")


class Kept:
    def __init__(self, ecosystem: str, today: date) -> None:
        self._path = data_folder() / "registry" / f"{ecosystem}.json"
        self._today, self._lock, self._new = today, threading.Lock(), False
        self._data = self._read(self._path)

    @staticmethod
    def _read(path: Path) -> dict:
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            if data["format"] == FORMAT and all(type(data[part]) is dict for part in PARTS):
                return data
        except (OSError, ValueError, KeyError, TypeError):
            pass  # the first time, or a file from another version of Deprecify
        return {"format": FORMAT, **{part: {} for part in PARTS}}

    def _version(self, part: str, name: str, version: str) -> tuple[bool, list | None]:
        """(whether it's known here, what was said). None: the registry has no answer."""
        found = self._data[part].get(f"{name}@{version}")
        if isinstance(found, str):  # the day that the registry said so
            return date.fromisoformat(found) + AGAIN > self._today, None
        return found is not None, found

    def about(self, name: str, version: str) -> tuple[bool, About | None]:
        known, found = self._version("about", name, version)
        return known, About(found[0], tuple(found[1]), tuple(found[2])) if found else None

    def inside(self, name: str, version: str) -> tuple[bool, list | None]:
        return self._version("inside", name, version)

    def newest(self, name: str, *, old_too: bool = False) -> str | None:
        """The newest version, if somebody asked today; `old_too`: or ever."""
        found = self._data["newest"].get(name)
        if found and (old_too or found[1] == self._today.isoformat()):
            return found[0]
        return None

    def _keep(self, part: str, at: str, said: list | str) -> None:
        with self._lock:
            self._data[part][at], self._new = said, True

    def keep(self, name: str, version: str, about: About | None) -> None:
        said = [about.licence, about.requires, about.optional] if about else None
        self._keep("about", f"{name}@{version}", said or self._today.isoformat())

    def keep_inside(self, name: str, version: str, said: list | None) -> None:
        self._keep("inside", f"{name}@{version}", said or self._today.isoformat())

    def keep_newest(self, name: str, version: str) -> None:
        self._keep("newest", name, [version, self._today.isoformat()])

    def save(self) -> None:
        if self._new:
            body = json.dumps(self._data, separators=(",", ":")).encode()
            with suppress(OSError):  # a full disk or a read-only home: it's asked again next time
                write_whole(self._path, body)
            self._new = False
