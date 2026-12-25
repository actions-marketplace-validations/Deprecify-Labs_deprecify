"""Look inside a wheel or a jar without downloading all of it: both are zip files, which keep
their list of contents at the end, so a few small pieces are enough. Nothing in them is run."""

from __future__ import annotations

import io
import json
import zipfile
from urllib.parse import quote, urlsplit

from deprecify.registry import pypi
from deprecify.registry.pypi import Get

PIECE = 1 << 16
MOST_PIECES = 400  # 25 MB


class Remote(io.RawIOBase):
    """A file on a registry that zipfile can read, a piece at a time."""

    def __init__(self, get: Get, host: str, path: str, size: int) -> None:
        self._get, self._host, self._path, self._size = get, host, path, size
        self._at, self._pieces = 0, {}

    def _piece(self, number: int) -> bytes:
        if number not in self._pieces:
            if len(self._pieces) >= MOST_PIECES:
                raise OSError("the package is too big to compare")
            first = number * PIECE
            last = min(first + PIECE, self._size) - 1
            body = self._get(self._host, self._path, f"{first}-{last}")
            if body is None or len(body) != last - first + 1:
                raise OSError("the registry didn't send that part of the file")
            self._pieces[number] = body
        return self._pieces[number]

    def readable(self) -> bool:
        return True

    def seekable(self) -> bool:
        return True

    def tell(self) -> int:
        return self._at

    def seek(self, offset: int, whence: int = 0) -> int:
        self._at = max(0, offset + (0, self._at, self._size)[whence])
        return self._at

    def readinto(self, buffer) -> int:
        end = min(self._at + len(buffer), self._size)
        if self._at >= end:
            return 0
        number, start = divmod(self._at, PIECE)
        part = self._piece(number)[start : start + end - self._at]
        buffer[: len(part)] = part
        self._at += len(part)
        return len(part)


def wheel(get: Get, name: str, version: str) -> zipfile.ZipFile | None:
    """The smallest wheel of this version; None when it only comes as source, which would have
    to be built, and so run, to know what it installs."""
    body = get(pypi.HOST, f"/pypi/{quote(name, safe='')}/{quote(version, safe='')}/json")
    files = json.loads(body)["urls"] if body else []
    wheels = [file for file in files if file["packagetype"] == "bdist_wheel"]
    if not wheels:
        return None
    best = min(wheels, key=lambda file: file["size"])
    url = urlsplit(best["url"])
    return zipfile.ZipFile(
        io.BufferedReader(Remote(get, url.netloc, url.path, best["size"]), PIECE)
    )
