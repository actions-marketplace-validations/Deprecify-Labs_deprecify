"""Will an upgrade break the code? Three answers, and "safe" is none of them:

* some lines: they use what a version on the way removed, by Deprecify's own knowledge base
* no break found: a small step, by its version numbers, that passes no removal we know of
* unknown: a big step
"""

from __future__ import annotations

from dataclasses import dataclass, field

from deprecify.advisories.data import normal
from deprecify.advisories.versions import key, small_step
from deprecify.deprecations import CheckReport, Finding
from deprecify.migrate.recipes import RECIPES


@dataclass
class Verdict:
    breaks: int | None  # lines of code; None: unknown
    effect: str
    recipes: list[str] = field(default_factory=list)


def _passed(finding: Finding, ecosystem: str, name: str, have: str, to: str) -> bool:
    """Whether going from `have` to `to` passes the version that removed this."""
    removed = finding.deprecation.removed_in.get(ecosystem)
    if not removed or ecosystem not in finding.pinned:
        return False
    package = finding.pinned[ecosystem][0]
    old, new, gone = (key(ecosystem, v) for v in (have, to, removed))
    if normal(ecosystem, package) != normal(ecosystem, name) or None in (old, new, gone):
        return False
    return old < gone <= new


def verdict(
    report: CheckReport, ecosystem: str, name: str, steps: list[tuple[str, str]], imported: bool
) -> Verdict:
    """`steps`: (from, to) for each version of the package that the repository holds."""
    removals = [
        finding
        for finding in report.findings
        if any(_passed(finding, ecosystem, name, have, to) for have, to in steps)
    ]
    if removals:
        lines = {(s.file, s.line) for f in removals for s in f.sites if s.kind != "import"}
        fixes = [r.id for f in removals for r in RECIPES if r.matches(f.deprecation)]
        text = "A version on the way to the new one removed that, so change them together."
        return Verdict(len(lines) or None, text, list(dict.fromkeys(fixes)))
    if all(small_step(ecosystem, have, to) for have, to in steps):
        return Verdict(0, "It's a small step by its version number, and it passes no removal that "
                          "we know of. Your tests can say more.")  # fmt: skip
    return Verdict(None, "It's a big step, and a new first number often changes how a package is "
                         "used. Read its release notes first." if imported else
                         "It's a big step. Your code doesn't import it, but a package that does "
                         "may need a new version too.")  # fmt: skip
