"""What a package puts on a computer: the names it's imported by, its commands, and whether
other programs find it by themselves, as pytest does with its plugins."""

from __future__ import annotations

import configparser
import re
import zipfile
from dataclasses import dataclass

from deprecify.known_apis import NPM, PYPI
from deprecify.registry import npm
from deprecify.registry.archive import wheel
from deprecify.registry.pypi import Get
from deprecify.registry.unpack import text

_COMMANDS = ("console_scripts", "gui_scripts")


@dataclass(frozen=True)
class Contents:
    modules: tuple[str, ...] = ()  # such as "bs4", or "google.genai" under a shared name
    commands: tuple[str, ...] = ()
    plugin: bool = False


def _modules(names: list[str]) -> tuple[str, ...]:
    """The top names, and the names under them when a folder has no __init__.py: `google` is
    shared by many packages, `google.genai` isn't."""
    code = (".py", ".so", ".pyd", ".pyi")
    files = [n for n in names if n.endswith(code) and not re.search(r"\.(dist-info|data)/", n)]
    packages = {
        n.rpartition("/")[0] for n in files if n.endswith(("/__init__.py", "/__init__.pyi"))
    }
    found = set()
    for name in files:
        folder, _, last = name.rpartition("/")
        way = folder.split("/") if folder else []
        for depth in range(1, len(way) + 1):
            if "/".join(way[:depth]) in packages:
                found.add(".".join(way[:depth]))
                break
        else:
            found.add(".".join([*way, last.split(".")[0]]))
    return tuple(sorted(found))


def _of_wheel(archive: zipfile.ZipFile) -> Contents:
    names = archive.namelist()
    points = next((n for n in names if n.endswith(".dist-info/entry_points.txt")), "")
    commands, plugin = [], False
    if points:
        read = configparser.ConfigParser(delimiters=("=",), strict=False, interpolation=None)
        read.optionxform = str
        read.read_string(text(archive, points))
        commands = [name for part in _COMMANDS if read.has_section(part) for name in read[part]]
        plugin = any(part not in _COMMANDS for part in read.sections())
    scripts = [n.rpartition("/")[2] for n in names if ".data/scripts/" in n]
    return Contents(_modules(names), tuple(dict.fromkeys([*commands, *scripts])), plugin)


def contents(get: Get, ecosystem: str, name: str, version: str) -> Contents | None:
    """None when that can't be known without running something."""
    if ecosystem == PYPI:
        archive = wheel(get, name, version)
        return _of_wheel(archive) if archive else None
    if ecosystem == NPM and (info := npm.page(get, name, version)) is not None:
        bins = info.get("bin") or {}
        own = [name.rpartition("/")[2]] if isinstance(bins, str) else list(bins)
        return Contents((name,), tuple(own), False)
    return None
