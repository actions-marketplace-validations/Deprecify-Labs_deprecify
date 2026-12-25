"""Licences, needs and newest versions for every package of a repository.

The nearest answer wins: the lockfile, then the package installed in the project's folder, then
an answer from before, and only then the registry. A slow or missing internet never fails an
audit: `note` says what wasn't asked, and the next audit goes on from there.
"""

from __future__ import annotations

from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path

from deprecify.licences import proper
from deprecify.packages.model import Inventory, Package
from deprecify.registry import questions, web
from deprecify.registry.asker import SECONDS, Asker
from deprecify.registry.installed import Installed
from deprecify.registry.kept import Kept
from deprecify.registry.model import About, Facts

AT_ONCE = 16


def look_up(
    root: Path, inventory: Inventory, *, offline: bool = False, today: date | None = None,
    get: Callable = web.get, seconds: float = SECONDS,
    say: Callable[[str], None] = lambda step: None,
) -> Facts:  # fmt: skip
    facts, local = Facts(), Installed(root)
    kept, asks = {name: Kept(name, today or date.today()) for name in questions.READ}, {}
    for (ecosystem, name), copies in inventory.by_name().items():
        if (ecosystem, name) in inventory.own:
            continue
        public = all(package.public for package in copies)
        if public and any(package.direct for package in copies):
            if last := kept[ecosystem].newest(name, old_too=offline):
                facts.newest[ecosystem, name] = last
            else:
                asks[ecosystem, name] = questions.newest(ecosystem, copies[0].name)
        for package in copies:
            _nearest(facts, asks, package, local, kept[ecosystem], public)
    if not offline and asks:
        _ask(facts, asks, kept, Asker(get, seconds, len(asks), say))
    for (ecosystem, name), last in facts.newest.items():  # no version is known: the newest one's
        known, about = kept[ecosystem].about(name, last)
        if known and about:
            facts.about.setdefault((ecosystem, name, ""), about)
    return facts


def _nearest(facts: Facts, asks: dict, package: Package, local, kept: Kept, public: bool) -> None:
    """Take what is known here, and note what to ask for."""
    at = (*package.key, package.version)
    if at in facts.about or at in asks or not package.version:
        return
    tree = bool(package.requires or package.id)  # the lockfile says what it needs
    if package.licence and tree:
        facts.about[at] = About(proper(package.licence))
        return
    known, about = kept.about(package.key[1], package.version)
    if not known:
        about = local.about(package)
    if about:
        facts.about[at] = about
    elif known:
        facts.missing.add(at)
    if public and not (about.licence if about else known):
        asks[at] = questions.about(package.ecosystem, package.name, package.version)


def _ask(facts: Facts, asks: dict, kept: dict[str, Kept], asker: Asker) -> None:
    with ThreadPoolExecutor(AT_ONCE) as pool:
        for at, said in zip(asks, pool.map(asker, asks.values()), strict=True):
            if said is asker:
                continue
            keep = kept[at[0]]
            if len(at) == 3:
                keep.keep(at[1], at[2], said)
                if said is None:
                    facts.missing.add(at)
                else:
                    facts.about[at] = said
            elif said is not None:
                keep.keep_newest(at[1], said[0])
                keep.keep(at[1], said[0], said[1])
                facts.newest[at] = said[0]
    for one in kept.values():
        one.save()
    facts.note = asker.note()
