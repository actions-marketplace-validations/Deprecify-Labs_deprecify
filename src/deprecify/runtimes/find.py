"""Find the files that say which version a project runs on. Read as text, never run."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

from deprecify import textfile
from deprecify.runtimes.read import read, wanted
from deprecify.scanner.files import SKIP_DIRS, excluded

MOST = 400_000  # bytes


@dataclass
class Runs:
    language: str
    version: str
    places: list[tuple[str, int]] = field(default_factory=list)  # (file, line)


def find(root: Path, exclude: tuple[str, ...] = ()) -> list[Runs]:
    found: dict[tuple[str, str], Runs] = {}
    for folder, folders, names in os.walk(root):
        here = Path(folder).relative_to(root).as_posix()
        prefix = "" if here == "." else here + "/"
        folders[:] = sorted(d for d in folders if d not in SKIP_DIRS
                            and not excluded(prefix + d, d, exclude))  # fmt: skip
        for name in sorted(names):
            file, path = prefix + name, Path(folder) / name
            if not wanted(name, file) or excluded(file, name, exclude) or path.is_symlink():
                continue
            try:
                text = textfile.read(path) if path.stat().st_size < MOST else ""
                said = list(read(name, file, text))
            except (OSError, ValueError, AttributeError, TypeError):
                continue  # the scan already says which files it couldn't read
            for language, version, line in said:
                if version:
                    runs = found.setdefault((language, version), Runs(language, version))
                    runs.places.append((file, line))
    return [found[at] for at in sorted(found)]
