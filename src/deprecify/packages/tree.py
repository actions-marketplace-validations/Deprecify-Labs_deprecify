"""What brings in what, for files that don't say: a requirements.txt that `pip freeze` or
pip-compile wrote lists every package, and only a few of them were chosen by a person."""

from __future__ import annotations

from collections import defaultdict

from deprecify.known_apis import NPM, PYPI
from deprecify.packages.model import Inventory
from deprecify.packages.used import Usage
from deprecify.registry.model import Facts

FROZEN = 0.9  # when this much of a requirements file is pinned, a tool probably wrote it


def fill(inventory: Inventory, facts: Facts, usage: Usage) -> None:
    """Join the packages of each manifest by what the registry says they need. In a frozen
    file, a package that another one needs and that the code doesn't import was brought in."""
    by_file = defaultdict(dict)
    for package in inventory.packages:
        if not package.id and package.ecosystem in (PYPI, NPM):
            by_file[package.file][package.key[1]] = package
    for file, packages in by_file.items():
        for name, package in packages.items():
            about = facts.of(package)
            package.id = name
            package.requires = [n for n in (about.requires if about else ()) if n in packages]
        needed = {n for package in packages.values() for n in package.requires if n != package.id}
        pinned = sum(1 for package in packages.values() if package.version)
        frozen = file.endswith((".txt", ".in")) and pinned >= FROZEN * len(packages)
        for name, package in packages.items():
            if frozen and name in needed and not usage.places(package.ecosystem, package.name):
                package.direct = False
        inventory.roots[file] = [name for name, package in packages.items() if package.direct]
