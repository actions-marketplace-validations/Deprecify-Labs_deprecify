"""The line of a lockfile or manifest that names a package. Looked up only for the packages
that something is said about, so reading a big lockfile stays quick."""

from __future__ import annotations

import re
from pathlib import Path

from deprecify import textfile
from deprecify.known_apis import MAVEN
from deprecify.packages.model import Package


def _patterns(package: Package) -> list[str]:
    name, version, id = (re.escape(t) for t in (package.name, package.version, package.id))
    file = package.file.rpartition("/")[2]
    if file in ("uv.lock", "poetry.lock"):
        return [rf'^name = "{name}"\nversion = "{version}"', rf'^name = "{name}"']
    if file in ("package-lock.json", "npm-shrinkwrap.json"):
        return [rf'^\s*"{id}": \{{', rf'^\s*"{name}": \{{']
    if file == "yarn.lock":
        return [rf'^\s+resolution: "{id}"', rf'^"?{id}[":,]']
    if file == "pnpm-lock.yaml":
        return [rf"^  ['\"]?/?{name}[@/]{version}"]
    if package.ecosystem == MAVEN:
        group, _, artifact = package.name.partition(":")
        both = rf"{re.escape(group)}['\":, ]+(?:name[:=\s'\"]+)?{re.escape(artifact)}"
        return [rf"<artifactId>\s*{re.escape(artifact)}\s*<", both, re.escape(artifact)]
    loose = re.sub(r"\\?[-_.]", "[-_.]", name)  # Foo_Bar and foo-bar are the same to PyPI
    return [rf"(?i)^\s*[\"']?{loose}(?![\w.-]*\w)", rf"(?i)(?<![\w@/.-]){loose}(?![\w-])"]


class Lines:
    """Finds lines, keeping each file's text for the next question about it."""

    def __init__(self, root: Path) -> None:
        self._root, self._texts = root, {}

    def _text(self, file: str) -> str:
        if file not in self._texts:
            try:
                self._texts[file] = textfile.read(self._root / file)
            except (OSError, UnicodeDecodeError):
                self._texts[file] = ""
        return self._texts[file]

    def of(self, package: Package) -> int:
        """Its line, or 1 when the file writes the name in a way this doesn't know."""
        text = self._text(package.file)
        for pattern in _patterns(package):
            if found := re.search(pattern, text, re.M):
                start = found.start() + len(found[0]) - len(found[0].lstrip())
                return text.count("\n", 0, start) + 1
        return 1
