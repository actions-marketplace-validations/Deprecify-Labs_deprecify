"""What a jar offers: its classes, by their file names."""

from __future__ import annotations

import io
import zipfile
from urllib.parse import quote

from deprecify.registry import maven
from deprecify.registry.pypi import Get


class Jar:
    def __init__(self, names: list[str]) -> None:
        self._classes = {
            name.removesuffix(".class").replace("/", ".").replace("$", ".")
            for name in names if name.endswith(".class")
        }  # fmt: skip

    def has(self, name: str) -> bool | None:
        return name in self._classes if self._classes else None  # none: it only names others


def jar(get: Get, name: str, version: str) -> Jar | None:
    artifact = quote(name.partition(":")[2])
    body = get(maven.HOST, f"{maven.folder(name)}/{quote(version)}/{artifact}-{quote(version)}.jar")
    return Jar(zipfile.ZipFile(io.BytesIO(body)).namelist()) if body else None
