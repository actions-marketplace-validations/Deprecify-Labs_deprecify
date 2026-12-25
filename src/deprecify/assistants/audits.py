"""What an assistant asks about a whole repository, and before it adds or upgrades a package.
Plain dictionaries, with every secret key hidden."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from deprecify import settings
from deprecify.advisories import SecurityList
from deprecify.audit import KINDS, Problem, audit
from deprecify.audit.choices import read
from deprecify.audit.engine import security_list
from deprecify.audit.score import score
from deprecify.audit.security_found import look
from deprecify.licences.kinds import judge, kind
from deprecify.output.audit_text import breaks
from deprecify.packages.model import Inventory, Package
from deprecify.registry import look_up, web

MOST, PLACES, SECONDS = 40, 15, 20
NO_SUCH = ("The registry has no package with this name. Don't add it: anybody can register a "
           "name that was made up, and put something harmful in it.")  # fmt: skip


def _told(problem: Problem) -> dict:
    places = [f"{p.file}:{p.line} {p.what}" for p in problem.places[:PLACES]]
    return {
        "id": problem.id, "kind": problem.kind, "severity": problem.severity,
        "title": problem.title, "when": problem.when, "why": problem.why, "fix": problem.fix,
        "if_you_upgrade": breaks(problem), "source": problem.source, "places": places,
        "more_places": len(problem.places) - len(places),
    }  # fmt: skip


def audit_repository(path: str = ".", only: str | None = None, **given: object) -> dict:
    """Everything that `deprecify audit` finds; `only`: one kind of problem."""
    if only is not None and only not in KINDS:
        return {"error": f"only must be one of {', '.join(KINDS)}"}
    found = audit(Path(path), remember=False, **given)
    wanted = [p for p in found.problems if only in (None, p.kind)]
    return {
        "root": found.check.scan.root, "score": score(found.problems),
        "files_scanned": found.check.scan.files_scanned, "checked": list(found.checked),
        "problems": [_told(problem) for problem in wanted[:MOST]],
        "more_problems": max(0, len(wanted) - MOST),
        "notes": [note for note in (found.security.note, found.stock.facts.note) if note],
    }  # fmt: skip


def _licence(path: str, package: Package, said: str) -> dict:
    rules = read(Path(path).resolve()).licences
    result, decides = judge(said, rules, ecosystem=package.ecosystem)
    return {"licence": said, "licence_result": result, "licence_asks": kind(decides).title}


def check_package(
    ecosystem: str, name: str, version: str = "", path: str = ".",
    listed: SecurityList | None = None, get: Callable = web.get,
) -> dict:  # fmt: skip
    """One version of a public package, or its newest one."""
    package = Package(ecosystem, name.strip(), version.strip(), "", direct=True)
    alone = not settings.load().lookups
    facts = look_up(Path(path), Inventory([package]), offline=alone, get=get, seconds=SECONDS)
    newest, licence = facts.newest.get(package.key, ""), facts.of(package)
    package.version = package.version or newest
    listed = listed or security_list(offline=False)
    about = listed.book(ecosystem).about(package.key[1]) if listed.made else []
    found = look([package], about)
    answer = {
        "name": package.name, "ecosystem": ecosystem, "version": package.version,
        "newest": newest, "harmful": bool(found and found.harmful),
        "security_problems": [
            {"id": a.id, "severity": a.severity, "title": a.title, "url": a.url}
            for a in (found.notices if found else [])
        ],
        "move_to": found.fixes[package.version] if found else "",
        "still_open_there": [a.id for a in found.left] if found else [],
        "security_list_from": listed.made.date().isoformat() if listed.made else None,
        "notes": [note for note in (listed.note, facts.note) if note],
    }  # fmt: skip
    if licence and licence.licence:
        answer |= _licence(path, package, licence.licence)
    if not newest and not facts.note and not alone:
        answer["notes"].append(NO_SUCH)
    return answer
