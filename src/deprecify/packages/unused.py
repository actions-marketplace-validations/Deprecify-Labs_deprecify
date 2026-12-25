"""Packages that the app asks for and never uses.

Being wrong here costs somebody a broken app, so there are five ways out before a package is
called unused: some file imports it; some file names it; another package needs it or works with
it; it's of a kind that works without being named; or nobody could look inside it to learn its
real import names and commands. Java is left out: its build files name what runs, and a class
can be loaded by its name.
"""

from __future__ import annotations

import tomllib
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from fnmatch import fnmatchcase
from functools import cache
from importlib import resources
from pathlib import Path

from deprecify.known_apis import NPM, PYPI
from deprecify.packages.main_names import Names
from deprecify.packages.mentions import mentioned
from deprecify.packages.model import Inventory
from deprecify.packages.used import Usage, modules
from deprecify.registry.contents import Contents
from deprecify.registry.model import Facts

Key = tuple[str, str]


@cache
def _implied() -> dict[str, list[str]]:
    text = (resources.files("deprecify.packages") / "implied.toml").read_text(encoding="utf-8")
    return tomllib.loads(text)


def _needed_by_others(inventory: Inventory, facts: Facts) -> set[Key]:
    """Everything that another package needs, or can use when it's there."""
    ids = {(p.file, p.id): p.key for p in inventory.packages if p.id}
    found = {ids[p.file, need] for p in inventory.packages for need in p.requires
             if (p.file, need) in ids}  # fmt: skip
    for (ecosystem, _, _), about in facts.about.items():
        found |= {(ecosystem, name) for name in (*about.requires, *about.optional)}
    return found


def _words(ecosystem: str, name: str, inside: Contents | None = None) -> list[str]:
    said = [name, *modules(ecosystem, name)]
    if inside:
        said += [*inside.modules, *inside.commands]
    return list(dict.fromkeys(word for word in said if word))


def unused(
    root: Path, inventory: Inventory, needed: Names, usage: Usage, facts: Facts,
    inside: Callable[[str, str, str], Contents | None], exclude: tuple[str, ...] = (),
) -> list[Key]:  # fmt: skip
    """`inside`: looks into a package, by registry, name and version."""
    others, versions = _needed_by_others(inventory, facts), {}
    for package in inventory.packages:
        if package.public and package.key not in inventory.own:
            versions[package.key] = package.version or facts.newest.get(package.key, "")
    left = {
        key: _words(*key)
        for key in needed
        if key[0] in (PYPI, NPM) and versions.get(key) and key not in others
        and not any(fnmatchcase(key[1], pattern) for pattern in _implied()[key[0]])
        and not usage.places(*key)
    }  # fmt: skip
    for key in mentioned(root, left, exclude):
        del left[key]
    with ThreadPoolExecutor(8) as pool:
        looked = dict(
            zip(left, pool.map(lambda key: inside(*key, versions[key]), left), strict=True)
        )
    sure = {}
    for key, found in looked.items():
        if found is None or found.plugin or not found.modules:
            continue
        if not any(usage.imports(key[0], module) for module in found.modules):
            sure[key] = _words(*key, found)
    return sorted(set(sure) - mentioned(root, sure, exclude))
