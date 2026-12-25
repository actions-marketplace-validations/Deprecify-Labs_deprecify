"""Work out the change that fixes some problems. Nothing is written here."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from deprecify import textfile
from deprecify.audit.problem import SHUTDOWN, Problem
from deprecify.fix.upgrade import Step, edit, steps
from deprecify.fix.upgrade.locks import ECOSYSTEM
from deprecify.fix.upgrade.manifest import by_hand
from deprecify.fix.upgrade.which import affected
from deprecify.known_apis import NPM, PYPI
from deprecify.migrate import FileChange, MigrationReport, migrate
from deprecify.migrate.recipes import recipe
from deprecify.migrate.recipes.model_ids import ModelIds
from deprecify.scanner.files import walk

UPGRADE, REMOVE = "upgrade", "remove"  # named beside the recipes, as what changed a file


@dataclass
class Made:
    report: MigrationReport  # what changes, and what a person should look at
    steps: list[Step] = field(default_factory=list)
    locks: list[str] = field(default_factory=list)  # lockfiles that need their own tool
    hand: list[dict[str, str]] = field(default_factory=list)  # {"file", "command"} to run
    locked_out: dict[str, str] = field(default_factory=dict)  # lockfile -> what its tool said


def _recipes(problems: list[Problem], picked: dict[str, str]) -> tuple[list[str], list]:
    """The recipes to run. Retired models are changed for these problems only, not for all."""
    ids = list(dict.fromkeys(name for p in problems for name in p.recipes))
    chosen = {old: new for p in problems for old, new in picked.items()
              if new in p.options.get(old, ())}  # fmt: skip
    if chosen and ModelIds.id not in ids:
        ids.insert(0, ModelIds.id)
    only = frozenset(p.id.partition(":")[2] for p in problems if p.kind == SHUTDOWN)
    return ids, [ModelIds(chosen, only)] if ModelIds.id in ids else []


def _required(ids: list[str], report: MigrationReport) -> list[Step]:
    """The packages whose requirement a recipe changed: their lockfile must follow."""
    ran = {name for change in report.changes for name in change.recipes}
    needs = [recipe(name) for name in ids if name in ran]
    return [
        Step(NPM if ".js" in r.suffixes else PYPI, r.requirement[0]) for r in needs if r.requirement
    ]


def make(tree: Path, problems: list[Problem], picked: dict[str, str], skip: tuple) -> Made:
    """`tree`: a clean copy. `picked`: retired model -> the one a person chose for it."""
    ids, extra = _recipes(problems, picked)
    empty = MigrationReport(str(tree), [])
    report = migrate(tree, ids, exclude=skip, extra=extra) if ids else empty
    moves = steps(problems)
    made = Made(report, moves + _required(ids, report))
    manifests = [p.relative_to(tree).as_posix() for p in walk(tree, skip)[1]]
    locks = {m: ECOSYSTEM[Path(m).name] for m in manifests if Path(m).name in ECOSYSTEM}
    texts = {change.file: change for change in report.changes}
    for file in manifests:
        if file in locks or (tree / file).is_symlink():
            continue
        before = textfile.read(tree / file)
        if textfile.LOST in before:
            continue
        after = now = texts[file].after if file in texts else before
        for step in moves:
            if command := by_hand(now, file, step):
                made.hand.append({"file": file, "command": command})
            after = edit(after, file, step)
        if after != now:
            why = REMOVE if all(s.remove for s in moves) else UPGRADE
            by = [*(texts[file].recipes if file in texts else []), why]
            texts[file] = FileChange(file, before, after, by)
    report.changes = [texts[file] for file in sorted(texts)]
    made.locks = affected(tree, locks, made.steps, [c.file for c in report.changes])
    # What stays is found by looking at the changed copy again (after.py), and named there
    said = [n for n in report.notes if not (n.file in made.locks and "lockfile" in n.message)
            and "more mention(s)" not in n.message]  # fmt: skip
    report.notes = list(dict.fromkeys(said))
    return made
