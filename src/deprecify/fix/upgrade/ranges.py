"""What a manifest should ask for: the new version, written the way the old one was."""

from __future__ import annotations

import re

from packaging.specifiers import InvalidSpecifier, SpecifierSet

from deprecify.advisories.versions import release

_PLAIN = re.compile(r"^[v=]*\d[\w.+-]*$")  # npm: 1.2.3, =1.2.3 and v1.2.3 are one version
_NODE_RANGE = re.compile(r"^(\^|~|>=)\s*v?(\d+(?:\.\d+){0,2}[\w.+-]*)$")


def python(asked: str, to: str) -> str | None:
    """None when what it asks for already allows the new version."""
    asked = asked.strip()
    if asked.startswith(("^", "~")) and not asked.startswith("~="):  # Poetry's own
        return None if _inside(asked, to, "pypi") else asked[0] + to
    if asked in ("", "*"):
        return None
    if asked[0].isdigit():  # Poetry again: a bare version means that one
        return to
    try:
        allowed = SpecifierSet(asked)
    except InvalidSpecifier:
        return None
    if allowed.contains(to, prereleases=True):
        return None
    exact = asked.startswith("==") and "," not in asked and "*" not in asked
    return f"=={to}" if exact else f"~={to}" if asked.startswith("~=") else f">={to}"


def node(asked: str, to: str) -> str | None:
    asked = asked.strip()
    if asked in ("", "*", "latest", "x"):
        return None
    if _PLAIN.match(asked):
        return (
            to if asked.count(".") == 2 else None if _inside("^" + asked, to, "npm") else f"^{to}"
        )
    if found := _NODE_RANGE.match(asked):
        return None if _inside(asked, to, "npm") else found[1] + to
    return f"^{to}"  # "1.x || 2.x" and other ways: one that is easy to read


def _inside(asked: str, to: str, ecosystem: str) -> bool:
    """Whether ^1.2.3, ~1.2.3 or >=1.2.3 allows `to`."""
    sign = ">=" if asked.startswith(">=") else asked[0]
    base, new = release(ecosystem, asked.lstrip("^~>= v")), release(ecosystem, to)
    if not base or not new:
        return False
    base, new = (tuple([*part, 0, 0, 0][:3]) for part in (base, new))
    if new < base:
        return False
    if sign == ">=":
        return True
    same = 2 if sign == "~" else next((i + 1 for i, n in enumerate(base) if n), 3)
    return new[:same] == base[:same]
