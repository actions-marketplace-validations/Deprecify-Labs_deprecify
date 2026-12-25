"""The notices file: every package the app ships, with its licence and copyright, as most
licences ask. The texts come from the packages installed in the project's folder. For one that
isn't installed there, the file links to its page and says so at the top."""

from __future__ import annotations

import re
from collections.abc import Iterable
from pathlib import Path

from deprecify import textfile
from deprecify.known_apis import MAVEN, NPM
from deprecify.packages.model import Package

_FILES = re.compile(r"^(licen[cs]e|copying|notice|copyright)([-_.].*)?$", re.I)
MOST = 200_000  # letters of one text
RULE = "-" * 78


def page(package: Package) -> str:
    name, version = package.name, package.version
    if package.ecosystem == NPM:
        return f"https://www.npmjs.com/package/{name}" + (f"/v/{version}" if version else "")
    if package.ecosystem == MAVEN:
        return f"https://central.sonatype.com/artifact/{name.replace(':', '/')}/{version}".rstrip(
            "/"
        )
    return f"https://pypi.org/project/{name}/{version}".rstrip("/") + "/"


def texts(folder: Path | None) -> list[str]:
    """The licence texts in an installed package, each once."""
    if folder is None:
        return []
    found = []
    for path in sorted([*folder.glob("*"), *folder.glob("licenses/**/*")]):
        if path.is_file() and _FILES.match(path.name):
            text = re.sub(r"\r\n?", "\n", textfile.read(path)).strip()[:MOST]
            if text and text not in found:
                found.append(text)
    return found


def notices(app: str, packages: Iterable[tuple[Package, str, Path | None]]) -> str:
    """`packages`: each with its licence, and the folder it's installed in, if it is."""
    parts, missing = [], 0
    for package, licence, folder in packages:
        try:
            said = texts(folder)
        except (OSError, ValueError):
            said = []
        missing += not said
        head = f"{package.name} {package.version}".strip()
        body = "\n\n".join(said) if said else "The text is on its page."
        parts.append(f"{RULE}\n{head}\nLicence: {licence}\n{page(package)}\n{RULE}\n\n{body}\n")
    count = f"{len(parts):,} package{'' if len(parts) == 1 else 's'}"
    lines = [f"Third-party notices for {app}", "", f"This app uses {count} made by other people."]
    if missing:
        lines += [
            f"For {missing:,} of them the licence text wasn't on this computer, so only a link is",
            "here. Install the project's packages in its folder and make this file again to get",
            "the texts.",
        ]
    lines += ["", "Made by Deprecify. A guide, not legal advice."]
    return "\n".join(lines) + "\n\n" + "\n".join(parts)
