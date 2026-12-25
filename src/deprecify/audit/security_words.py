"""A security problem in plain words: what is wrong with a package, and what to do."""

from __future__ import annotations

from typing import TYPE_CHECKING

from deprecify.advisories.versions import release

if TYPE_CHECKING:
    from deprecify.advisories import Advisory
    from deprecify.audit.security_found import Found

SHOWN = 3  # versions named in a sentence
HARM = (
    "It was reported to run code that harms the person who installs it. Treat every computer "
    "that installed it as unsafe, and change the keys that were on it."
)


def _headline(notice: Advisory, name: str) -> str:
    """Its title, without the package's name in front: people see that already."""
    start, colon, rest = notice.title.partition(":")
    same = colon and rest.strip() and start.strip().lower() == name.lower()
    return rest.strip() if same else notice.title


def title(found: Found) -> str:
    name, count = found.packages[0].name, len(found.notices)
    if found.harmful:
        return f"{name} is a harmful package"
    if count == 1:
        return _headline(found.notices[0], name) or f"A known security problem in {name}"
    return f"{count} known security problems in {name}"


def why(found: Found) -> str:
    worst, count = found.notices[0], len(found.notices)
    if found.harmful:
        return HARM
    rated = f"rated {worst.severity}" if worst.severity else "not rated yet"
    if count > 1:
        headline = _headline(worst, found.packages[0].name) or worst.id
        return f"The most serious: {headline.rstrip('.')} ({rated})."
    known = f"Known as {worst.cve or worst.id}, {rated}"
    return f"{known}, public since {worst.published}." if worst.published else f"{known}."


def _by_release(pair: tuple[str, str], ecosystem: str) -> tuple:
    return release(ecosystem, pair[0]), pair[0]


def named(notices: list[Advisory]) -> str:
    """ "CVE-2026-1, CVE-2026-2 and 3 more"."""
    names, more = [a.cve or a.id for a in notices[:SHOWN]], len(notices) - SHOWN
    return ", ".join(names) + (f" and {more} more" if more > 0 else "")


def when(found: Found) -> str:
    if found.harmful:
        return "Remove it"
    if not any(found.fixes.values()):
        return "No fix yet"
    return "Partly fixable" if found.left else "Fix ready"


def fix(found: Found) -> str:
    first = found.packages[0]
    if found.harmful:
        safe = [to for to in found.fixes.values() if to]
        return f"Remove it now, or move to {safe[0]}." if safe else "Remove it now."
    pairs = sorted(found.fixes.items(), key=lambda p: _by_release(p, first.ecosystem))
    ready, parts = [(have, to) for have, to in pairs if to], []
    if len(ready) == 1:
        parts.append(f"Upgrade {first.name} to {ready[0][1]} or later.")
    elif ready:
        told = ", ".join(f"{have} to {to}" for have, to in ready[:SHOWN])
        more = f", and {len(ready) - SHOWN} more" if len(ready) > SHOWN else ""
        parts.append(f"Upgrade {told}{more}, or later.")
    if found.left:
        parts.append(f"No version fixes {named(found.left)} yet.")
    return " ".join(parts)
