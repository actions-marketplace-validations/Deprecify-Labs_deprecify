"""Which entries cover a version, and the version to move to."""

from __future__ import annotations

import re
from collections.abc import Iterable

from deprecify.advisories.data import Advisory
from deprecify.advisories.versions import early, key

# When npm removes a harmful package, it publishes this empty version in its place, so that nobody
# can take the name again: https://github.com/npm/security-holder
_PLACEHOLDER = re.compile(r"0\.0\.1-security(\.\d+)?")


def covers(advisory: Advisory, ecosystem: str, version: str) -> bool:
    if advisory.harmful and ecosystem == "npm" and _PLACEHOLDER.fullmatch(version):
        return False
    if version in advisory.versions:
        return True
    if advisory.harmful and not advisory.ranges and not advisory.versions:
        return True  # all of it, whatever the version
    have = key(ecosystem, version)
    if have is None:
        return False  # not a version its registry can read
    if any(k is not None and k == have for k in (key(ecosystem, v) for v in advisory.versions)):
        return True
    for introduced, fixed, last in advisory.ranges:
        start, end, final = (key(ecosystem, v) for v in (introduced, fixed, last))
        if introduced not in ("", "0") and (start is None or have < start):
            continue
        if fixed and (end is None or have >= end):
            continue
        if last and (final is None or have > final):
            continue
        return True
    return False


def affecting(about: Iterable[Advisory], ecosystem: str, version: str) -> list[Advisory]:
    return [advisory for advisory in about if covers(advisory, ecosystem, version)]


def lowest_fix(about: list[Advisory], ecosystem: str, version: str) -> tuple[str, list[Advisory]]:
    """The version above `version` with the fewest known problems, the lowest of those, and what
    stays open there. ("", all of them) when no version is better. `about` is everything known
    about the package, so a problem that the new version brings counts too."""
    have, left = key(ecosystem, version), affecting(about, ecosystem, version)
    if have is None:
        return "", left
    best = ""
    named = {fixed for a in about for _, fixed, _ in a.ranges if fixed}
    above = [(k, v) for v in named if (k := key(ecosystem, v)) is not None and k > have]
    for _, candidate in sorted(above, key=lambda pair: pair[0]):
        if early(ecosystem, candidate) and not early(ecosystem, version):
            continue
        still = affecting(about, ecosystem, candidate)
        if len(still) < len(left):
            best, left = candidate, still
        if not left:
            break
    return best, left
