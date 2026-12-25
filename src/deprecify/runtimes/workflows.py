"""The versions that a GitHub workflow sets up: `python-version: ["3.12", "3.14"]`."""

from __future__ import annotations

import re
from collections.abc import Iterator

from deprecify.runtimes.versions import short

Wanted = Iterator[tuple[str, str, int]]  # language, version, line

_SETUP = re.compile(
    r"^\s*-?\s*(python|node|java)-version\s*:\s*(\[[^\]]*\]|[^\n#]*)((?:\n\s+-[^\n:]*)*)", re.M
)


def line_of(text: str, found: re.Match, group: int) -> int:
    return text.count("\n", 0, found.start(group)) + 1


def is_workflow(file: str) -> bool:
    return ".github/workflows/" in f"/{file}"


def workflow(text: str) -> Wanted:
    """A job that tests several versions is making sure of them: only when it tests nothing
    newer than an old one does the project depend on that one. So the newest is what counts."""
    newest: dict[str, tuple] = {}
    for found in _SETUP.finditer(text):
        language = found[1]
        for one in re.findall(r"[\w.*-]+", re.sub(r"\n\s+-", " ", found[2] + found[3])):
            version = short(language, one)
            if version and (rank := tuple(int(n) for n in version.split("."))):
                best = newest.get(language)
                if best is None or rank > best[0]:
                    newest[language] = (rank, version, line_of(text, found, 2))
    for language, (_, version, line) in newest.items():
        yield language, version, line
