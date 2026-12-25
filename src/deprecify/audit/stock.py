"""Everything a project is built on: its packages, what is known about each, which ones the app
itself needs, which of them nobody uses, and the language versions it runs on."""

from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

from deprecify.packages import Inventory
from deprecify.packages import read as read_packages
from deprecify.packages.imports import ImportFinder
from deprecify.packages.lines import Lines
from deprecify.packages.main_names import Names, main_names, mark_dev
from deprecify.packages.paths import Paths
from deprecify.packages.private import mark_private
from deprecify.packages.tree import fill
from deprecify.packages.unused import unused
from deprecify.packages.used import Usage
from deprecify.registry import Facts, look_up, web
from deprecify.registry.inside import Inside
from deprecify.runtimes import Runs, find
from deprecify.scanner.files import walk

_NO_DEV = ("yarn.lock", "uv.lock", "requirements.txt", "package.json", "pyproject.toml", "Pipfile")


@dataclass
class Stock:
    root: Path
    inventory: Inventory = field(default_factory=Inventory)
    facts: Facts = field(default_factory=Facts)
    needed: Names = field(default_factory=dict)  # what the app asks for, not its developers
    usage: Usage = field(default_factory=lambda: Usage(ImportFinder()))
    unused: list[tuple[str, str]] = field(default_factory=list)
    runs: list[Runs] = field(default_factory=list)
    whole: bool = True  # False when some packages couldn't be looked up

    def __post_init__(self) -> None:
        self.lines, self.ways = Lines(self.root), Paths(self.inventory)


def _partial(root: Path) -> bool:
    """A sparse checkout leaves files out, so "no file uses it" can't be said."""
    try:
        settings = (root / ".git/config").read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return False
    return bool(re.search(r"(?im)^\s*sparsecheckout\s*=\s*true", settings))


def take(
    root: Path, exclude: tuple[str, ...], imports: ImportFinder, *,
    offline: bool = False, get: Callable = web.get,
    say: Callable[[str], None] = lambda step: None,
) -> Stock:  # fmt: skip
    """`offline`: ask nobody, and use what is known on this computer."""
    manifests = walk(root, exclude)[1]
    inventory, needed, usage = (
        read_packages(root, manifests),
        main_names(root, manifests),
        Usage(imports),
    )
    mark_private(root, inventory)
    facts = look_up(root, inventory, offline=offline, get=get, say=say)
    fill(inventory, facts, usage)
    files = {p.file for p in inventory.packages if p.file.rpartition("/")[2] in _NO_DEV
             or p.file.endswith(".txt")}  # fmt: skip
    mark_dev(inventory, needed, files)
    idle, inside = [], Inside(get)
    say("Looking for what nothing uses")
    if not (offline or facts.note or _partial(root)):
        idle = unused(root, inventory, needed, usage, facts, inside, exclude)
        inside.save()
    return Stock(root, inventory, facts, needed, usage, idle, find(root, exclude),
                 whole=not (offline or facts.note))  # fmt: skip
