"""Every scan is saved on this computer, one entry per day, so History can show how the score
moved and why. Only problem names are kept: no code. Nothing is sent anywhere."""

from __future__ import annotations

import hashlib
import json
from collections import Counter
from collections.abc import Iterable
from datetime import date, timedelta
from pathlib import Path

from deprecify.audit.problem import Problem
from deprecify.audit.score import cost, points, score
from deprecify.places import data_folder, write_whole

KEEP = 400  # days


def _kept(problem: Problem) -> dict:
    said = {"title": problem.title, "severity": problem.severity, "kind": problem.kind,
            "cost": cost(problem)}  # fmt: skip
    if problem.notices:  # so a new one about the same package shows
        said |= {"subject": problem.subject, "notices": [n["id"] for n in problem.notices]}
    return said


def day(problems: list[Problem], on: date, checked: Iterable[str]) -> dict:
    """One day's entry: the score, what it was made of, and which kinds were looked for."""
    return {
        "date": on.isoformat(),
        "score": score(problems),
        "points": round(points(problems), 2),
        "severities": dict(Counter(p.severity for p in problems)),
        "kinds": dict(Counter(p.kind for p in problems)),
        "checked": list(checked),
        "problems": {p.id: _kept(p) for p in problems},
    }


def path_for(root: Path) -> Path:
    where = str(root.resolve())
    name = "".join(ch if ch.isalnum() or ch in "-_." else "-" for ch in root.name)[:40]
    mark = hashlib.sha256(where.encode()).hexdigest()[:12]
    return data_folder() / "scans" / f"{name or 'root'}-{mark}.json"


def load(root: Path) -> list[dict]:
    """The saved days, oldest first; none when there are none, or the file is damaged."""
    try:
        days = json.loads(path_for(root).read_text(encoding="utf-8"))["days"]
        return [d for d in days if isinstance(d["problems"], dict) and d["date"] and d["score"]]
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return []


def add(days: list[dict], new: dict) -> list[dict]:
    """The latest scan of a day replaces that day's earlier ones."""
    oldest = (date.fromisoformat(new["date"]) - timedelta(days=KEEP)).isoformat()
    kept = [d for d in days if oldest <= d["date"] != new["date"]]
    return sorted([*kept, new], key=lambda d: d["date"])


def save(root: Path, days: list[dict]) -> bool:
    """False when it can't be written, such as in a read-only container: a scan still works."""
    body = json.dumps({"root": str(root.resolve()), "days": days}, ensure_ascii=False)
    try:
        write_whole(path_for(root), body.encode())
    except OSError:
        return False
    return True


def remember(root: Path, problems: list[Problem], on: date, checked: Iterable[str]) -> list[dict]:
    """Save today's scan and give back every day kept."""
    days = add(load(root), day(problems, on, checked))
    save(root, days)
    return days
