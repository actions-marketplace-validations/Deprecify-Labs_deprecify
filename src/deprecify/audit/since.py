"""An audit against an earlier one, such as the branch a pull request goes into."""

from __future__ import annotations

from dataclasses import dataclass, field

from deprecify.audit.problem import Problem


@dataclass
class Since:
    new: list[Problem] = field(default_factory=list)
    gone: list[str] = field(default_factory=list)  # titles
    was: int | None = None  # the score then


def since(problems: list[Problem], before: dict) -> Since:
    """`before`: a report saved as JSON. A problem that somebody ignored then isn't new now. A
    kind that wasn't checked then can't be compared, so nothing of it is called new."""
    known = {p["id"] for name in ("problems", "ignored") for p in before[name]}
    checked, now = set(before.get("checked", [])), {p.id for p in problems}
    return Since(
        [p for p in problems if p.id not in known and p.kind in checked],
        [p["title"] for p in before["problems"] if p["id"] not in now],
        before.get("score", {}).get("now"),
    )
