"""Open a report saved as JSON in the dashboard: it shows everything, and nothing in it can
change. That's how Explore's projects and the example on the website are the real dashboard."""

from __future__ import annotations

import json
from pathlib import Path

from deprecify.audit.report import FORMAT
from deprecify.ui.state import State

NEEDED = ("repo", "score", "problems", "ignored", "services", "read")


class Saved(State):
    live = False

    def __init__(self, path: Path, data: dict) -> None:
        super().__init__(path.resolve().parent, [])
        self.data, self.finished = data, path.stat().st_mtime

    def rescan(self) -> bool:
        return False

    def snippet(self, file: str, line: int) -> None:
        return None  # the code beside a saved report may be another version, or another project


def read(path: Path) -> dict:
    """A saved report. Raises ValueError, in words, for any other file."""
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError) as exc:
        raise ValueError(f"can't read {path}: {exc}") from exc
    if not isinstance(data, dict) or not all(name in data for name in NEEDED):
        raise ValueError(f"{path} isn't a report made by `deprecify audit --json`")
    if data.get("format", 0) > FORMAT:
        raise ValueError(f"{path} was made by a newer Deprecify ({data.get('deprecify')})")
    return data


def opened(path: Path, exclude: list[str]) -> State:
    return State(path, exclude) if path.is_dir() else Saved(path, read(path))
