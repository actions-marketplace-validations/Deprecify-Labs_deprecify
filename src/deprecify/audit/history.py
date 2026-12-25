"""What changed between one saved day and the next: new problems, the ones that went away, and
the ones that became more or less serious.

Only the kinds of problem that both days looked for are compared. The first day with a new
check would otherwise blame the code for problems that were always there."""

from __future__ import annotations

NAMED = 50  # problems named for each day; the counts are always whole
FIRST = ["shutdown"]  # what days saved before `checked` was looked for


def _moved(before: dict, after: dict, kinds: set[str]) -> list[dict]:
    """The problems in `after` that aren't in `before`, the costliest first."""
    new = [
        {"id": name, **about}
        for name, about in after.items()
        if name not in before and about.get("kind") in kinds
    ]
    return sorted(new, key=lambda p: (-p.get("cost", 0), p["id"]))


def _more(before: dict, after: dict) -> list[dict]:
    """Packages that were a problem already, and have another known one since."""
    found = []
    for name, about in after.items():
        added = set(about.get("notices", [])) - set(before.get(name, about).get("notices", []))
        if added:
            some = "a new known problem" if len(added) == 1 else f"{len(added)} new known problems"
            found.append({"id": name, **about, "title": f"{about['subject']} has {some}"})
    return found


def _changed(before: dict, after: dict) -> list[dict]:
    """The same problem, more or less serious: a deadline came closer, or a fix moved it."""
    return [
        {"id": name, **about, "was": before[name]["severity"]}
        for name, about in after.items()
        if name in before and before[name]["severity"] != about["severity"]
    ]


def changes(days: list[dict]) -> list[dict]:
    """Every day with its score, its counts and what moved it. The first day has nothing to be
    compared with, so nothing on it counts as new."""
    told, before = [], None
    for day in days:
        now, last = day["problems"], before["problems"] if before else {}
        looked = set(day.get("checked", FIRST))
        both = looked & set(before.get("checked", FIRST)) if before else set()
        new = [*_moved(last, now, both), *(_more(last, now) if both else [])]
        gone, changed = _moved(now, last, both), _changed(last, now)
        entry = {key: value for key, value in day.items() if key != "problems"}
        lists = {"new": new, "gone": gone, "changed": changed}
        for name, items in lists.items():
            entry[name] = [{k: v for k, v in i.items() if k != "notices"} for i in items[:NAMED]]
            entry[f"{name}_count"] = len(items)
        entry["started"] = sorted(looked - set(before.get("checked", FIRST))) if before else []
        told.append(entry)
        before = day
    return told
