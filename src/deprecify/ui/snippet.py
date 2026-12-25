"""The code around a place an audit reported."""

from __future__ import annotations

from pathlib import Path

from deprecify.scanner.files import language_of
from deprecify.yourcode.keys import mask

CONTEXT = 3  # lines shown above and below a place in source code
MAX_LINE = 300  # characters kept from each line


def places(data: dict) -> set[tuple[str, int]]:
    """Every (file, line) in a report: the only code the page may ask for."""
    rows = [*data["problems"], *data["ignored"], *data["services"]]
    return {(place["file"], place["line"]) for row in rows for place in row["places"]}


def snippet(root: Path, file: str, line: int) -> dict | None:
    """The lines around a place. Config files and manifests show only the line itself, so
    nearby settings such as keys stay off the page."""
    path = (root / file).resolve()
    if not path.is_relative_to(root) or not path.is_file():
        return None  # a link that leads outside the folder
    try:
        text = path.read_text(encoding="utf-8-sig", errors="replace")
    except OSError:
        return None
    lines = mask(text).splitlines()
    if not 0 < line <= len(lines):
        return None
    around = CONTEXT if language_of(path.name) else 0
    start = max(1, line - around)
    shown = [text[:MAX_LINE] for text in lines[start - 1 : line + around]]
    return {"file": file, "line": line, "start": start, "lines": shown}
