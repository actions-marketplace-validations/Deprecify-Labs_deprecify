"""`deprecify audit` as one HTML file: the dashboard itself, with this report inside it. There is
no code in it unless somebody asks, so it can go to a manager or a customer."""

from __future__ import annotations

from pathlib import Path

from deprecify.audit import Audit, to_dict
from deprecify.ui.onefile import page
from deprecify.ui.snippet import snippet

MOST = 20  # places of one problem that come with their code


def _code(root: Path, problems: list[dict]) -> dict[str, dict]:
    """ "file:line" -> the lines around it, with every key hidden."""
    found = {}
    for place in (place for problem in problems for place in problem["places"][:MOST]):
        if shown := snippet(root, place["file"], place["line"]):
            found[f"{place['file']}:{place['line']}"] = shown
    return found


def render(audit: Audit, with_code: bool = False) -> str:
    report = to_dict(audit)
    if with_code:
        report["code"] = _code(Path(audit.check.scan.root), report["problems"])
    return page(report)
