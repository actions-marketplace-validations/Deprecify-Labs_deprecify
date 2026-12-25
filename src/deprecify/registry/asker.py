"""Runs the requests, and stops when time is up or the internet is away."""

from __future__ import annotations

import time
from collections.abc import Callable

SECONDS = 60  # for all of it together; the rest waits for the next audit
STEP = 20  # packages between two words to the page
FAILURES = 8  # then the internet is taken to be away
_WRONG = (OSError, ValueError, KeyError, TypeError, AttributeError, SyntaxError)


class Asker:
    def __init__(
        self, get: Callable, seconds: float, all: int = 0,
        say: Callable[[str], None] = lambda step: None,
    ) -> None:  # fmt: skip
        self._get, self._until = get, time.monotonic() + seconds
        self._say, self._all = say, f"{all:,}"
        self.failed, self.left, self._asked = 0, 0, 0

    def __call__(self, job: Callable) -> object:
        if self.failed >= FAILURES or time.monotonic() > self._until:
            self.left += 1
            return self
        if self._asked % STEP == 0:
            done = f"{self._asked:,} of {self._all}"
            self._say(f"Looking up licences and newest versions: {done}")
        self._asked += 1
        try:
            return job(self._get)
        except _WRONG:
            self.failed += 1
            self.left += 1
            return self

    def note(self) -> str:
        if not self.left:
            return ""
        many = f"{self.left:,} package" + ("s" if self.left != 1 else "")
        why = "the internet didn't answer" if self.failed else "time was up"
        return f"{many} couldn't be looked up: {why}. The next scan goes on from there."
