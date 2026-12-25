"""Licences and needs of packages that are installed in the project's own folder: read from
node_modules and from a virtual environment there. Nothing is run."""

from __future__ import annotations

import json
from dataclasses import replace
from email.parser import HeaderParser
from pathlib import Path

from deprecify.advisories.data import normal
from deprecify.known_apis import NPM, PYPI
from deprecify.licences import from_python
from deprecify.licences.notices import texts
from deprecify.licences.texts import one
from deprecify.packages.model import Package
from deprecify.registry import npm
from deprecify.registry.model import About
from deprecify.registry.pypi import needs

ENVIRONMENTS = (".venv", "venv", "env")
_WRONG = (OSError, ValueError, KeyError, TypeError, AttributeError, UnicodeDecodeError)


class Installed:
    def __init__(self, root: Path) -> None:
        self._root, self._python = root, {}

    def _folders(self, package: Package) -> list[Path]:
        """The folder of the file that names it, and each one above, up to the project's."""
        here = (self._root / package.file).parent
        above = [here, *here.parents]
        return above[: above.index(self._root) + 1] if self._root in above else [here]

    def _site(self, folder: Path) -> dict[str, tuple[str, Path]]:
        """{package: (version, its METADATA file)} for a folder's virtual environment."""
        if folder not in self._python:
            found = {}
            for name in ENVIRONMENTS:
                for place in ("lib/python*/site-packages", "Lib/site-packages"):
                    for info in (folder / name).glob(f"{place}/*.dist-info"):
                        what, _, version = info.name.removesuffix(".dist-info").rpartition("-")
                        found.setdefault(normal(PYPI, what), (version, info))
            self._python[folder] = found
        return self._python[folder]

    def folder(self, package: Package) -> Path | None:
        """Where this version of it is installed."""
        for above in self._folders(package):
            if package.ecosystem == PYPI:
                version, info = self._site(above).get(package.key[1], ("", None))
                if info and version == package.version:
                    return info
            elif package.ecosystem == NPM:
                inside = package.id if package.id.startswith("node_modules/") else ""
                flat = f"{package.name}@{package.version}".replace("/", "+")
                for at in (inside, f"node_modules/{package.name}",
                           f"node_modules/.pnpm/{flat}/node_modules/{package.name}"):  # fmt: skip
                    if at and self._version(above / at) == package.version:
                        return above / at
        return None

    @staticmethod
    def _version(folder: Path) -> str:
        try:
            return json.loads((folder / "package.json").read_text(encoding="utf-8"))["version"]
        except _WRONG:
            return ""

    def about(self, package: Package) -> About | None:
        folder = self.folder(package) if package.version else None
        if folder is None:
            return None
        try:
            if package.ecosystem == NPM:
                found = npm.read(json.loads((folder / "package.json").read_text(encoding="utf-8")))
                return found if found.licence else replace(found, licence=one(texts(folder)))
            said = HeaderParser().parsestr((folder / "METADATA").read_text(encoding="utf-8"))
        except _WRONG:
            return None
        licence = from_python(said.get("License-Expression", ""), said.get("License", ""),
                              said.get_all("Classifier", []))  # fmt: skip
        return About(licence or one(texts(folder)), *needs(said.get_all("Requires-Dist", [])))
