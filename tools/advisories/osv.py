"""Turn OSV's records for one registry into the small rows that Deprecify reads
(src/deprecify/advisories/data.py says what a row holds)."""

from __future__ import annotations

import json
import re
import zipfile
from collections import defaultdict
from pathlib import Path

from deprecify.advisories.data import Advisory, normal
from deprecify.advisories.match import covers
from deprecify.advisories.versions import key
from tools.advisories.cvss import LEVELS, level

WORDS = {"CRITICAL": "critical", "HIGH": "high", "MODERATE": "medium", "LOW": "low"}
ORDER = [name for _, name in LEVELS]
TITLE = 140


def ranges(affected: dict, ecosystem: str) -> list[list[str]]:
    """[introduced, fixed, last_affected] for each stretch of versions that is affected."""
    found = []
    for item in affected.get("ranges", []):
        if item["type"] == "GIT":
            continue
        events = [(kind, value) for event in item["events"] for kind, value in event.items()]
        events = [(kind, value) for kind, value in events if kind != "limit"]
        # In version order; at the same version, a fix ends one stretch before the next starts.
        order = {"fixed": 0, "introduced": 1, "last_affected": 2}
        known = [
            (
                value != "0",
                None if value == "0" else key(ecosystem, value),
                order[kind],
                kind,
                value,
            )
            for kind, value in events
        ]
        if any(late and at is None for late, at, *_ in known):
            continue  # a version nobody can place, such as a date: no guess about the others
        start = None
        for _, _, _, kind, value in sorted(known, key=lambda e: (e[0], e[1] if e[0] else 0, e[2])):
            if kind == "introduced":
                start = value if start is None else start
            elif start is not None:
                found.append([start, *((value, "") if kind == "fixed" else ("", value))])
                start = None
        if start is not None:
            found.append([start, "", ""])
    return found


def title(record: dict) -> str:
    """Its summary, or the first sentence of its text."""
    text = record.get("summary") or re.split(r"(?<=[.!?])\s", record.get("details") or "")[0]
    text = " ".join(re.sub(r"[`*#]|\[([^\]]*)\]\([^)]*\)", r"\1", text).split())
    text = "".join(ch for ch in text if ch.isprintable())
    return text if len(text) <= TITLE else text[:TITLE].rsplit(" ", 1)[0] + "…"


def rated(record: dict) -> tuple[int, str]:
    """(how sure, how serious): a level somebody chose is worth more than one worked out."""
    word = WORDS.get(str((record.get("database_specific") or {}).get("severity", "")).upper())
    if word:
        return 2, word
    levels = [level(item["score"]) for item in record.get("severity", [])]
    found = min((name for name in levels if name), key=ORDER.index, default="")
    return (1, found) if found else (0, "")


def _one(records: list[tuple[dict, list, list]], ecosystem: str) -> list:
    """One row for a problem that several databases describe under their own names."""
    names = {n for record, _, _ in records for n in (record["id"], *record.get("aliases", []))}
    best = min(records, key=lambda r: (not r[0]["id"].startswith("GHSA"), r[0]["id"]))[0]
    sure = max(rated(record)[0] for record, _, _ in records)
    levels = [name for record, _, _ in records for s, name in [rated(record)] if s == sure and name]
    stretches = [list(s) for s in dict.fromkeys(tuple(s) for _, found, _ in records for s in found)]
    seen = Advisory("", "", "", "", "", tuple(tuple(s) for s in stretches), ())
    listed = dict.fromkeys(v for _, _, versions in records for v in versions)
    alone = [v for v in listed if not covers(seen, ecosystem, v)]
    cve = min((n for n in names if n.startswith("CVE-")), default="")
    day = min(record.get("published", "")[:10] for record, _, _ in records)
    return [best["id"], cve, min(levels, key=ORDER.index, default=""), title(best), day,
            stretches, alone]  # fmt: skip


def _groups(records: list[tuple[dict, list, list]]) -> list[list]:
    """Records that share a name, such as a CVE number, are the same problem."""
    groups: list[tuple[set, list]] = []
    for entry in records:
        names, together = {entry[0]["id"], *entry[0].get("aliases", [])}, [entry]
        apart = []
        for others, members in groups:
            if names & others:
                names, together = names | others, members + together
            else:
                apart.append((others, members))
        groups = [*apart, (names, together)]
    return [members for _, members in groups]


def read(packed: Path, registry: str, ecosystem: str) -> dict:
    """{"known": ..., "harmful": ...} from OSV's all.zip. `registry` is OSV's name for it."""
    known, harmful = defaultdict(list), {}
    with zipfile.ZipFile(packed) as archive:
        for name in archive.namelist():
            record = json.loads(archive.read(name))
            if record.get("withdrawn"):
                continue
            for affected in record.get("affected", []):
                package = affected.get("package", {})
                if package.get("ecosystem") != registry:
                    continue  # the same problem in another registry's package
                found, versions = ranges(affected, ecosystem), affected.get("versions", [])
                entry = (record, found, versions)
                if record["id"].startswith("MAL-"):
                    _harm(harmful, normal(ecosystem, package["name"]), entry)
                elif found or versions:
                    known[normal(ecosystem, package["name"])].append(entry)
    rows = {name: sorted(_one(group, ecosystem) for group in _groups(entries))
            for name, entries in sorted(known.items())}  # fmt: skip
    return {"known": rows, "harmful": dict(sorted(harmful.items()))}


def _harm(harmful: dict, name: str, entry: tuple[dict, list, list]) -> None:
    """[] and [] mean every version. Two reports about one package are put together."""
    record, found, versions = entry
    everything = ["0", "", ""] in found or not (found or versions)
    now = [record["id"].removeprefix("MAL-"), [] if everything else found,
           [] if everything else versions]  # fmt: skip
    before = harmful.get(name)
    if before and not everything and before[1:] != [[], []]:
        now = [before[0], before[1] + found, list(dict.fromkeys(before[2] + versions))]
    elif before and not everything:
        now = before
    harmful[name] = now
