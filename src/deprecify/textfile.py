"""Reading and writing text files in the encoding they came in.

UTF-8, with or without a byte-order mark, and UTF-16, which Windows PowerShell writes
for `pip freeze > requirements.txt`.
"""

from __future__ import annotations

import codecs
import re
from pathlib import Path

_BOMS = (
    (codecs.BOM_UTF8, "utf-8-sig"),
    (codecs.BOM_UTF16_LE, "utf-16"),
    (codecs.BOM_UTF16_BE, "utf-16"),
)

LOST = "\ufffd"  # what `decode` puts where bytes aren't text in the file's encoding


def encoding_of(raw: bytes) -> str:
    return next((name for bom, name in _BOMS if raw.startswith(bom)), "utf-8")


def decode(raw: bytes) -> str:
    return raw.decode(encoding_of(raw), errors="replace").lstrip("﻿")


def read(path: Path) -> str:
    return decode(path.read_bytes())


def write(path: Path, text: str, like: bytes) -> None:
    path.write_bytes(encode(text, like))


def encode(text: str, like: bytes) -> bytes:
    """`text` in the encoding and line endings `like` (the file's bytes as read) used:
    a recipe adds lines ending in \n, which in a Windows (CRLF) file must end in \r\n."""
    encoding = encoding_of(like)
    if _crlf(like.decode(encoding, errors="replace")):
        text = re.sub(r"(?<!\r)\n", "\r\n", text)
    if encoding == "utf-16":  # keep the byte order the file had
        bom = like[:2]
        codec = "utf-16-le" if bom == codecs.BOM_UTF16_LE else "utf-16-be"
        return bom + text.encode(codec)
    return text.encode(encoding)


def _crlf(text: str) -> bool:
    """True for a file whose lines all end in \r\n."""
    return "\r\n" in text and text.count("\n") == text.count("\r\n")
