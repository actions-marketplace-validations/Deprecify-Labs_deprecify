"""A title for a change, for its commit, its branch and its pull request."""

from __future__ import annotations

from deprecify.audit.problem import SECURITY, Problem
from deprecify.migrate import recipe


def _one(problem: Problem, picked: dict[str, str]) -> str:
    if problem.remove:
        return f"Remove {problem.subject}"
    if problem.upgrade:
        targets = list(dict.fromkeys(problem.upgrade.values()))
        return f"Upgrade {problem.subject}" + (f" to {targets[0]}" if len(targets) == 1 else "")
    if problem.recipes and problem.recipes != ["model-ids"]:
        said = recipe(next(r for r in problem.recipes if r != "model-ids")).title
        short = said.partition(":")[0]  # "openai 0.x to 1.x", without what that changes
        return f"Move {short}" if " to " in short else said
    moved = [(old, new) for old, new in picked.items() if old in problem.options]
    if len(moved) == 1:
        return f"Replace {moved[0][0]} with {moved[0][1]}"
    return f"Replace retired {problem.subject} models"


def _listed(names: list[str]) -> str:
    return f"{', '.join(names[:-1])} and {names[-1]}" if names[1:] else names[0]


def title(problems: list[Problem], picked: dict[str, str]) -> str:
    if len(problems) == 1:
        return _one(problems[0], picked)
    if all(p.upgrade and not p.recipes for p in problems):
        names = sorted({p.subject for p in problems})
        safety = (
            " with known security problems" if all(p.kind == SECURITY for p in problems) else ""
        )
        return (
            f"Upgrade {_listed(names)}"
            if len(names) <= 3
            else f"Upgrade {len(names)} packages{safety}"
        )
    if all(p.remove for p in problems):
        names = sorted({p.subject for p in problems})
        return (
            f"Remove {_listed(names)}"
            if len(names) <= 3
            else f"Remove {len(names)} unused packages"
        )
    return f"Fix {len(problems)} problems found by Deprecify"
