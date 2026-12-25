"""Packages that come from somebody's own registry. Their names are never sent to a public one.

A lockfile says where each package comes from. For the rest, the project's settings do: .npmrc,
.yarnrc.yml, and --index-url in a requirements file. `--extra-index-url` is left alone: with it,
pip asks PyPI for the same names too.
"""

from __future__ import annotations

import re
from collections import defaultdict
from pathlib import Path

from deprecify import textfile
from deprecify.known_apis import NPM, PYPI
from deprecify.packages.model import Inventory

_PUBLIC = re.compile(
    r"^https?://(registry\.(npmjs|yarnpkg)\.(org|com)|(\w+\.)?pypi\.org|pypi\.python\.org)"
)
_NPMRC = re.compile(r"^\s*(?:(@[\w.-]+):)?registry\s*=\s*[\"']?(\S+?)[\"']?\s*$", re.M)
_YARN_ALL = re.compile(r"^npmRegistryServer:\s*[\"']?([^\"'\s]+)", re.M)
_YARN_SCOPE = re.compile(
    r"^ {2}[\"']?@?([\w.-]+)[\"']?:\s*\n(?: {4}.*\n)*? {4}npmRegistryServer:\s*[\"']?([^\"'\s]+)",
    re.M,
)
_INDEX = re.compile(r"^\s*(?:-i|--index-url)[\s=]+(\S+)", re.M)


def _read(path: Path) -> str:
    try:
        return textfile.read(path)
    except (OSError, ValueError):
        return ""


def _npm(folder: Path) -> set[str]:
    """The scopes with a registry of their own; "" for everything."""
    found = {
        scope for scope, url in _NPMRC.findall(_read(folder / ".npmrc")) if not _PUBLIC.match(url)
    }
    yarn = _read(folder / ".yarnrc.yml")
    found |= {"" for url in _YARN_ALL.findall(yarn) if not _PUBLIC.match(url)}
    return found | {f"@{name}" for name, url in _YARN_SCOPE.findall(yarn) if not _PUBLIC.match(url)}


def mark_private(root: Path, inventory: Inventory) -> None:
    by_file = defaultdict(list)
    for package in inventory.packages:
        by_file[package.file].append(package)
    for file, packages in by_file.items():
        here = (root / file).parent
        folders = [here, *here.parents]
        folders = folders[: folders.index(root) + 1] if root in folders else [here]
        scopes = set().union(*(_npm(folder) for folder in folders))
        index = _INDEX.search(_read(root / file)) if file.endswith((".txt", ".in")) else None
        for package in packages:
            if (
                package.ecosystem == NPM
                and scopes & {"", package.name.partition("/")[0]}
                or package.ecosystem == PYPI
                and index
                and not _PUBLIC.match(index[1])
            ):
                package.public = False
