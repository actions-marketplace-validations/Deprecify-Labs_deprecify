"""What the checks on the project's own code found, as problems."""

from __future__ import annotations

import tomllib
from functools import cache
from importlib import resources

from deprecify.audit.parts import part
from deprecify.audit.problem import CODE, Place, Problem
from deprecify.yourcode import keys
from deprecify.yourcode.model import Hit

JOINED = {"action-tag", "action-branch"}  # one problem for the whole project, not one per file


@cache
def rules() -> dict[str, dict[str, str]]:
    text = (resources.files("deprecify.yourcode") / "rules.toml").read_text(encoding="utf-8")
    return tomllib.loads(text)


def _problem(rule: str, file: str, hits: list[Hit]) -> Problem:
    secret = rule.startswith("secret-")
    says = dict(rules()["secret" if secret else rule])
    if secret:
        key = keys.kinds()[rule.removeprefix("secret-")]
        says |= {"title": says["title"].format(name=key.title), "source": key.page}
    # A workflow runs with the project's own rights, also the one that is called tests.yml
    places = [Place(h.file, h.line, h.what, "code" if rule.startswith("workflow") else part(h.file))
              for h in sorted(set(hits), key=lambda hit: (hit.file, hit.line))]  # fmt: skip
    return Problem(
        id=f"code:{rule}" + (f":{file}" if file else ""),
        kind=CODE,
        subject=file or "GitHub workflows",
        places=places,
        **says,
    )


def problems(hits: list[Hit]) -> list[Problem]:
    """One problem for each file, so ignoring one doesn't hide the same mistake elsewhere."""
    groups: dict[tuple[str, str], list[Hit]] = {}
    for hit in hits:
        groups.setdefault((hit.rule, "" if hit.rule in JOINED else hit.file), []).append(hit)
    return [_problem(rule, file, found) for (rule, file), found in groups.items()]
