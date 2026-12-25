"""Following what a user sends into the text of a database query, inside one function.

Only what can be followed counts: a value that comes from the web request, goes into the text of
an SQL query, and isn't turned into a number or checked against a list on the way. That misses
some, and is nearly always right about the rest. Each language says how its code is written.
"""

from __future__ import annotations

import re
from typing import Any

SQL = re.compile(
    r"^\W*(select\s.+\sfrom|insert\s+into|update\s.+\sset|delete\s+from|replace\s+into|with\s.+\sas"
    r"|(create|drop|alter|truncate)\s+(table|database|user|view|index|schema))\b", re.I | re.S,
)  # fmt: skip


class Flow:
    """What one function does with the text that a user sent."""

    def __init__(self, sent: set[str], checked: set[str]) -> None:
        self.checked = checked  # names that are compared with what's allowed
        self.sent = sent - checked  # names that hold what a user sent
        self.queries: set[str] = set()  # names that hold a query with that text in it
        self.plain: set[str] = set()  # names that hold a query without it

    def tainted(self, node: Any) -> bool:
        """Whether a user decides what this is."""
        raise NotImplementedError

    def words(self, node: Any) -> str:
        """The fixed text in an expression, in the order it's written."""
        raise NotImplementedError

    def named(self, node: Any) -> str:
        """The name, when this is only a name."""
        raise NotImplementedError

    def query(self, node: Any) -> bool:
        """Whether this is the text of a query that has something in it that a user sent."""
        if name := self.named(node):
            return name in self.queries
        return bool(SQL.search(self.words(node))) and self.tainted(node)

    def set(self, name: str, value: Any, more: bool = False) -> None:
        """`name = value`, or `name += value` with `more`."""
        if name in self.checked:
            return
        sent = self.tainted(value)
        bad = self.query(value) or (more and sent and name in self.plain | self.queries)
        plain = not bad and bool(SQL.search(self.words(value)))
        for held, now in ((self.queries, bad), (self.sent, sent), (self.plain, plain)):
            if now:
                held.add(name)
            elif not more:
                held.discard(name)

    def forget(self, name: str) -> None:
        """The name means something else from here, such as a parameter of an inner function."""
        for held in (self.sent, self.queries, self.plain):
            held.discard(name)
