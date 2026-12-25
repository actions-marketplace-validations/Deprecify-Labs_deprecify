"""Which of two versions is newer, by each registry's own rules.

* PyPI:  PEP 440, read by `packaging`, the library pip uses
* npm:   Semantic Versioning 2.0
* Maven: Maven's own order (advisories/maven_versions.py)

`key()` gives something that sorts, or None for a version its registry can't read. Two keys
are only comparable when they come from the same ecosystem.
"""

from __future__ import annotations

import re
from collections.abc import Iterable
from functools import lru_cache

from packaging.version import InvalidVersion, Version

from deprecify.advisories import maven_versions
from deprecify.known_apis import MAVEN, NPM, PYPI

_SEMVER = re.compile(r"^[v=\s]*(\d+)(?:\.(\d+))?(?:\.(\d+))?(?:-([0-9A-Za-z.-]+))?(?:\+\S+)?\s*$")


def _semver(text: str) -> tuple | None:
    found = _SEMVER.match(text)
    if found is None:
        return None
    major, minor, patch, pre = found.groups()
    release = (int(major), int(minor or 0), int(patch or 0))
    if not pre:
        return release, 1, ()
    # Numbers sort before words, and by value: 1.0.0-2 < 1.0.0-10 < 1.0.0-alpha
    parts = tuple((0, int(p), "") if p.isdigit() else (1, 0, p) for p in pre.split("."))
    return release, 0, parts


@lru_cache(maxsize=50_000)
def key(ecosystem: str, version: str):
    version = version.strip()
    if not version:
        return None
    if ecosystem == NPM:
        return _semver(version)
    if ecosystem == MAVEN:
        return maven_versions.key(version)
    try:
        return Version(version)
    except InvalidVersion:
        return None


def in_order(ecosystem: str, versions: Iterable[str]) -> list[str]:
    """Oldest first. Text that no registry reads, such as "latest", stands before them."""
    keys = {version: key(ecosystem, version) for version in sorted(versions)}
    odd = [version for version in keys if keys[version] is None]
    return odd + sorted((v for v in keys if keys[v] is not None), key=lambda v: keys[v])


def early(ecosystem: str, version: str) -> bool:
    """A version made before its release: alpha, beta, rc, snapshot."""
    parsed = key(ecosystem, version)
    if parsed is None:
        return False
    if ecosystem == PYPI:
        return parsed.is_prerelease
    return parsed[1] == 0 if ecosystem == NPM else maven_versions.early(version)


def release(ecosystem: str, version: str) -> tuple[int, ...]:
    """Its leading numbers, such as (2, 31, 0); () when it has none."""
    found = re.match(r"[v=\s]*(?:\d+!)?(\d+(?:\.\d+)*)", version)
    return tuple(int(n) for n in found.group(1).split(".")) if found else ()


def small_step(ecosystem: str, have: str, to: str) -> bool:
    """Whether the numbers promise that nothing breaks: the same first number, or before 1.0
    the same first two. A promise that packages make and don't always keep."""
    old, new = release(ecosystem, have), release(ecosystem, to)
    if not old or not new or old[0] != new[0]:
        return False
    return old[0] > 0 or (old[1:2] or (0,)) == (new[1:2] or (0,))
