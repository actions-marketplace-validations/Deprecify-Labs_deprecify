"""SPDX licence expressions: "MIT OR Apache-2.0", "(MIT AND BSD-3-Clause)", "GPL-2.0-only WITH
Classpath-exception-2.0". Read into nested tuples: ("OR", left, right), or a licence's name."""

from __future__ import annotations

import re
from collections.abc import Callable

_PARTS = re.compile(r"\(|\)|[^\s()]+")
_LATER = re.compile(r"(-only|-or-later|\+)$", re.I)

Tree = str | tuple


def base(name: str) -> str:
    """GPL-3.0-or-later, GPL-3.0-only and GPL-3.0+ ask the same of you: GPL-3.0."""
    return _LATER.sub("", name)


class _Reader:
    """Reads an expression from left to right. AND binds tighter than OR, and WITH tighter still."""

    def __init__(self, text: str) -> None:
        self.parts, self.at = _PARTS.findall(text), 0

    def next(self) -> str:
        return self.parts[self.at].upper() if self.at < len(self.parts) else ""

    def take(self) -> str:
        self.at += 1
        return self.parts[self.at - 1]

    def name(self) -> str:
        if self.next() in ("", "(", ")", "AND", "OR", "WITH"):
            raise ValueError("a licence's name is missing")
        return self.take()

    def one(self) -> Tree:
        if self.next() == "(":
            self.take()
            inside = self.either()
            if self.next() != ")":
                raise ValueError("a bracket isn't closed")
            self.take()
            return inside
        name = self.name()
        if self.next() != "WITH":
            return name
        self.take()
        return f"{name} WITH {self.name()}"

    def joined(self, word: str, inner: Callable[[], Tree]) -> Tree:
        left = inner()
        while self.next() == word:
            self.take()
            left = (word, left, inner())
        return left

    def either(self) -> Tree:
        return self.joined("OR", lambda: self.joined("AND", self.one))


def parse(text: str) -> Tree | None:
    """None when it isn't an expression."""
    reader = _Reader(text)
    try:
        tree = reader.either()
    except (ValueError, RecursionError):
        return None
    return tree if not reader.next() else None


def leaves(tree: Tree) -> list[str]:
    return [tree] if isinstance(tree, str) else [*leaves(tree[1]), *leaves(tree[2])]


def written(tree: Tree, inside: str = "") -> str:
    """The tree as text again, with brackets only where they are needed."""
    if isinstance(tree, str):
        return tree
    word, left, right = tree
    text = f"{written(left, word)} {word} {written(right, word)}"
    return f"({text})" if inside == "AND" and word == "OR" else text
