"""What the dashboard shows: the latest audit of a folder.

An audit runs in a background thread, so the page opens at once and shows progress.
Code is only shown around the places the audit reported, and only inside the folder.
"""

from __future__ import annotations

import threading
import time
from collections.abc import Callable
from pathlib import Path

from deprecify.audit import Audit, audit, to_dict
from deprecify.audit.choices import Choices, read
from deprecify.ui.snippet import places, snippet


class State:
    live = True  # it can scan again, and change deprecify.toml

    def __init__(self, root: Path, exclude: list[str], run: Callable[..., Audit] = audit) -> None:
        self.root, self.exclude, self._run = root.resolve(), list(exclude), run
        self._lock = threading.Lock()
        self.audit: Audit | None = None
        self.data: dict | None = None
        self.error: str | None = None
        self.scanning, self.step = False, ""
        self.finished: float | None = None  # when the last scan ended, as a Unix time
        self._places: set[tuple[str, int]] = set()  # (file, line) the page may show

    def rescan(self) -> bool:
        """Start a scan in the background. False when one is already running."""
        with self._lock:
            if self.scanning:
                return False
            self.scanning = True
        threading.Thread(target=self._scan, daemon=True).start()
        return True

    def _scan(self) -> None:
        found, error = None, None
        try:
            found = self._run(self.root, exclude=self.exclude, say=self.say)
            data = to_dict(found)
        except Exception as exc:  # shown on the page; the server keeps running
            error = f"{exc.__class__.__name__}: {exc}"
        with self._lock:
            if error is None:
                self.audit, self.data, self._places = found, data, places(data)
            self.error, self.scanning, self.finished = error, False, time.time()

    def say(self, step: str) -> None:
        self.step = step

    def choices(self) -> Choices:
        return read(self.root)

    def settle(self) -> None:
        """deprecify.toml changed: sort the problems again, without another scan."""
        with self._lock:
            if self.audit is not None:
                self.audit.settle(self.choices(), remember=True)
                self.data = to_dict(self.audit)

    def problem(self, id: str):
        """The problem with this id, ignored or not; None when the last audit has none."""
        found = self.audit.found if self.audit else []
        return next((p for p in found if p.id == id), None)

    def status(self) -> dict:
        state = "scanning" if self.scanning else "failed" if self.error else "ready"
        return {"state": state, "root": str(self.root), "error": self.error,
                "finished": self.finished, "live": self.live, "step": self.step}  # fmt: skip

    def snippet(self, file: str, line: int) -> dict | None:
        return snippet(self.root, file, line) if (file, line) in self._places else None
