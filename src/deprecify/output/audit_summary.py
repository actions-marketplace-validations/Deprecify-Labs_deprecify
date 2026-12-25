"""An audit in a sentence or two: what moved, what was found, and what wasn't checked."""

from __future__ import annotations

from deprecify.audit import KINDS, Audit
from deprecify.audit.history import changes
from deprecify.output.labels import plural

KIND = {
    "shutdown": "shutdown",
    "security": "security",
    "code": "your code",
    "outdated": "outdated",
    "licence": "licence",
    "unused": "unused",
}


def moved(audit: Audit) -> str:
    """Today against the last saved day before it, or against the report that was given."""
    if audit.since is not None:
        return f"Against that report: {len(audit.since.new)} new, {len(audit.since.gone)} gone."
    if len(audit.days) < 2:
        return ""
    before, now = changes(audit.days)[-2:]
    since, was = before["date"], before["score"]
    if not (now["new_count"] or now["gone_count"] or now["changed_count"]) and was == now["score"]:
        return f"Nothing changed since {since}."
    counts = f"{now['new_count']} new, {now['gone_count']} gone"
    return f"Since {since}: {counts}, score {was} to {now['score']}."


def summary(audit: Audit) -> str:
    if not audit.problems:
        return "Nothing that Deprecify checks is wrong in the files it read."
    counts = [(k, sum(p.kind == k for p in audit.problems)) for k in KINDS]
    return ", ".join(f"{n} {KIND[k]}" for k, n in counts if n) + "."


def notes(audit: Audit) -> list[str]:
    """What wasn't checked, and why: "nothing found" is only true of what was looked at."""
    known, said = audit.security, []
    if known.note:
        said.append(known.note)
    if known.made is None:
        said.append("Security problems weren't checked.")
    elif known.old:
        age = plural(known.age(), "day")
        said.append(f"The security list is {age} old, so newer problems are missing.")
    if audit.stock.facts.note:
        said.append(audit.stock.facts.note)
    elif not audit.stock.whole:
        said.append("Newest versions and licences weren't looked up.")
    if audit.choices.error:
        said.append(audit.choices.error)
    return said
