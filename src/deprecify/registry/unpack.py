"""Read files inside a package, in memory and up to a limit. A package can be made to do harm: a
small file in it can unpack to gigabytes, or the package can be broken on purpose. It is never
installed or run here, and nothing from it is written to the disk."""

from __future__ import annotations

import configparser
import io
import lzma
import tarfile
import zipfile
import zlib
from collections.abc import Iterator

ONE = 20_000_000  # bytes, unpacked: one file
ALL = 600_000_000  # bytes, unpacked: how far into a .tgz to look
# Everything that reading a strange or broken package can raise
BROKEN = (
    OSError, ValueError, KeyError, TypeError, AttributeError, RuntimeError, EOFError,
    zipfile.BadZipFile, tarfile.TarError, zlib.error, lzma.LZMAError, configparser.Error,
)  # fmt: skip


def _up_to(file, most: int) -> str:
    body = file.read(most + 1)
    if len(body) > most:
        raise ValueError("a file in the package is too big to read")
    return body.decode("utf-8", "replace")


def text(archive: zipfile.ZipFile, name: str, most: int = ONE) -> str:
    """A file of a wheel. What the wheel says about its size isn't trusted."""
    with archive.open(name) as file:
        return _up_to(file, most)


def tarred(body: bytes, wanted, most: int = ONE) -> Iterator[tuple[str, str]]:
    """The name and text of each file of an npm package that `wanted(name)` picks."""
    with tarfile.open(fileobj=io.BytesIO(body), mode="r:gz") as archive:
        for member in archive:
            if member.offset_data + member.size > ALL:
                raise ValueError("the package is too big to read")
            if member.isfile() and wanted(member.name):
                yield member.name, _up_to(archive.extractfile(member), most)
