"""Run recipes over a repository: `check` says which files each recipe should look at."""

from __future__ import annotations

import os
from collections.abc import Iterable
from pathlib import Path

from deprecify.deprecations import KnowledgeBase, check, load
from deprecify.migrate.model import MigrationReport
from deprecify.migrate.recipe import Recipe
from deprecify.migrate.recipes import RECIPES, recipe
from deprecify.migrate.working import WorkingCopy
from deprecify.models import CallSite
from deprecify.scanner.files import walk


def _files(chosen: Recipe, report, sources: list[str], read) -> dict[str, list[CallSite]]:
    """The files a recipe should rewrite: those its entries flag, and any it also wants
    (test files that patch "openai.ChatCompletion.create" by name, for example)."""
    found: dict[str, list[CallSite]] = {}
    for finding in report.findings:
        if chosen.matches(finding.deprecation):
            for site in finding.sites:
                found.setdefault(site.file, []).append(site)
    if not found:  # nothing in this repository needs the recipe
        return {}
    for file in sources:
        if file not in found and file.endswith(chosen.suffixes) and chosen.also(read(file)):
            found[file] = []
    return {f: s for f, s in sorted(found.items()) if f.endswith(chosen.suffixes)}


def migrate(
    root: str | os.PathLike[str],
    recipes: Iterable[str] = (),
    *,
    exclude: Iterable[str] = (),
    knowledge_base: KnowledgeBase | None = None,
    extra: Iterable[Recipe] = (),
) -> MigrationReport:
    """What every recipe (or the ones named) would change. Writes nothing. `extra` adds
    recipes not built in, such as a provider kit's (--kit)."""
    kb = knowledge_base if knowledge_base is not None else load()
    chosen = [recipe(name, extra) for name in recipes] or [*RECIPES, *extra]
    report = check(root, exclude=exclude, knowledge_base=kb)
    base = Path(report.scan.root)
    out = MigrationReport(str(base), [r.id for r in chosen], unread=list(report.scan.errors))
    copy = WorkingCopy(base, out)
    sources, manifests = (
        [path.relative_to(base).as_posix() for path in paths]
        for paths in walk(base, tuple(exclude))
    )
    for current in chosen:
        found = _files(current, report, sources, copy.read)
        if _rewrite(current, found, copy, kb):
            _edit_manifests(current, sources, manifests, copy)
    out.changes += copy.changes()
    return out


def _rewrite(chosen: Recipe, found: dict, copy: WorkingCopy, kb: KnowledgeBase) -> bool:
    """Run one recipe on its files. True when it changed any."""
    done, touched = {}, False
    for file, sites in found.items():
        done[file] = (copy.read(file), *chosen.rewrite(copy.read(file), file, sites, kb))
    for file, (before, after, notes) in chosen.settle(done).items():
        copy.report.notes += notes
        if after != before:
            copy.change(file, after, chosen.id)
            touched = True
    return touched


def _edit_manifests(chosen: Recipe, sources: list, manifests: list, copy: WorkingCopy) -> None:
    def used(needle: str, kinds=chosen.suffixes) -> bool:  # still in a source file?
        return any(needle in copy.read(file) for file in sources if file.endswith(kinds))

    for file in manifests:
        after, notes = chosen.manifest_edit(copy.read(file), file, used)
        copy.report.notes += notes
        if after != copy.read(file):
            copy.change(file, after, chosen.id)
