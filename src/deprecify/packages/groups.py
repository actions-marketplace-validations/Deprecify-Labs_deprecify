"""What a package is for, in a word: AI, Web, Data and so on. "Other" when nobody said."""

from __future__ import annotations

import tomllib
from fnmatch import fnmatchcase
from functools import lru_cache
from importlib import resources

OTHER = "Other"


@lru_cache(1)
def _groups() -> list[tuple[str, dict[str, None], list[str]]]:
    """(group, the names in it, the patterns in it)."""
    text = (resources.files("deprecify.packages") / "groups.toml").read_text(encoding="utf-8")
    return [
        (group, dict.fromkeys(n for n in names if "*" not in n), [n for n in names if "*" in n])
        for group, names in tomllib.loads(text).items()
    ]


@lru_cache(20_000)
def group(name: str) -> str:
    """`name`: as advisories.data.normal() writes it. A plain name beats a pattern."""
    for title, names, _ in _groups():
        if name in names:
            return title
    for title, _, patterns in _groups():
        if any(fnmatchcase(name, pattern) for pattern in patterns):
            return title
    return OTHER
