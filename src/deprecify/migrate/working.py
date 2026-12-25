"""The files as a migration sees them: in memory, with nothing written until `apply`."""

from __future__ import annotations

from pathlib import Path

from deprecify import textfile
from deprecify.migrate.model import FileChange, MigrationReport, Note

LINK = "Not changed: a symbolic link. The file it points to is changed if it's in this repository"
NOT_TEXT = "Not changed: this file isn't UTF-8 text. Save it as UTF-8, then run this again"


class WorkingCopy:
    def __init__(self, base: Path, report: MigrationReport) -> None:
        self.base, self.report = base, report
        self._texts: dict[str, str] = {}  # what each file says now
        self._before: dict[str, str] = {}  # what a changed one said at first
        self._changed_by: dict[str, list[str]] = {}

    def read(self, file: str) -> str:
        if file not in self._texts:
            self._texts[file] = textfile.read(self.base / file)
        return self._texts[file]

    def change(self, file: str, after: str, by: str) -> None:
        if (self.base / file).is_symlink():  # writing through it could reach outside the repo
            self.report.notes.append(Note(file, 1, by, LINK))
            return
        if textfile.LOST in self.read(file):  # writing it back would spoil those letters
            self.report.notes.append(Note(file, 1, by, NOT_TEXT))
            return
        self._before.setdefault(file, self.read(file))
        self._texts[file] = after
        self._changed_by.setdefault(file, []).append(by)

    def changes(self) -> list[FileChange]:
        return [
            FileChange(file, before, self._texts[file], self._changed_by[file])
            for file, before in self._before.items()
        ]
