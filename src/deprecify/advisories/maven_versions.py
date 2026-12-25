"""Maven's version order, as its ComparableVersion defines it:
https://maven.apache.org/pom.html#version-order-specification

Numbers sort above words, `1.0` equals `1` and `1-ga`, and the words that Maven knows sort as
alpha < beta < milestone < rc < snapshot < (the release) < sp < any other word.
Words sort below `-1`, which sorts below `.1`.
"""

from __future__ import annotations

import re
from functools import cmp_to_key

_ALIASES = {"ga": "", "final": "", "release": "", "cr": "rc"}
_SHORT = {"a": "alpha", "b": "beta", "m": "milestone"}  # only right before a number: 1.0-a1
_ORDER = ("alpha", "beta", "milestone", "rc", "snapshot", "", "sp")
_TOKEN = re.compile(r"([.-]?)(\d+|[^\W\d]+|_+)")

Token = tuple[str, int | str]  # (separator, number or word)


def _tokens(version: str) -> list[Token]:
    raw = _TOKEN.findall(version.lower())
    tokens: list[Token] = []
    for i, (separator, text) in enumerate(raw):
        # Going from digits to letters, or back, counts as a hyphen: 1.0alpha1 = 1.0-alpha-1
        separator = separator or ("-" if i else ".")
        if text.isdigit():
            tokens.append((separator, int(text)))
            continue
        before_number = i + 1 < len(raw) and raw[i + 1][1].isdigit() and not raw[i + 1][0]
        word = _SHORT.get(text, text) if before_number else text
        tokens.append((separator, _ALIASES.get(word, word)))
    return _trimmed(tokens)


def _trimmed(tokens: list[Token]) -> list[Token]:
    """Zeros and release words mean nothing at the end, or before a hyphen or a word."""
    kept: list[Token] = []
    for i, token in enumerate(tokens):
        kept.append(token)
        following = tokens[i + 1] if i + 1 < len(tokens) else ("-", 0)
        if following[0] == "-" or isinstance(following[1], str):
            while len(kept) > 1 and kept[-1][1] in (0, ""):
                kept.pop()
    return kept


def _rank(token: Token) -> tuple:
    separator, value = token
    if isinstance(value, int):
        return (3 if separator == "." else 2, value, "")
    return (1, _ORDER.index(value) if value in _ORDER else len(_ORDER), value)


def _filler(other: Token) -> Token:
    """What the shorter version has in that place: a zero for a number, a release for a word."""
    return (other[0], 0 if isinstance(other[1], int) else "")


def compare(left: str, right: str) -> int:
    a, b = _tokens(left), _tokens(right)
    for i in range(max(len(a), len(b))):
        x = a[i] if i < len(a) else _filler(b[i])
        y = b[i] if i < len(b) else _filler(a[i])
        if _rank(x) != _rank(y):
            return -1 if _rank(x) < _rank(y) else 1
    return 0


_KEY = cmp_to_key(compare)


def key(version: str):
    return _KEY(version) if re.search(r"\d", version) else None


def early(version: str) -> bool:
    return any(word in _ORDER[:5] for _, word in _tokens(version) if isinstance(word, str))
