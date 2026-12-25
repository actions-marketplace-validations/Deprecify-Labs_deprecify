"""Whether a key is a real one, or one that somebody made up for an example or a test."""

from __future__ import annotations

import base64
import math
import re
import zlib
from collections import Counter

NEAR = 300  # characters around a key that say what it's for, or hold an AWS key's other half
_PRETEND = re.compile(
    r"example|xxxx|x-x-x|your|fake|dummy|placeholder|sample|redact|change|secret|insert|notreal"
    r"|test|mock|12345678|87654321|abcdefgh|01234567|00000000|aaaaaa|\.\.\.\.|\*\*\*|devstore",
    re.I,
)
_PUBLIC = re.compile(r"firebase|authDomain|messagingSenderId|maps\.google|maps/api|youtubei"
                     r"|innertube|\bgms\b|mobilesdk|current_key", re.I)  # fmt: skip
_DIGITS = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz"
_AZURITE = "Eby8vdM02xNOcqFlqUwJPLlmEtlCDXJ1OUzFT50uSRZ6IFsuFq2UVErCz4I6tq"  # everyone's test key


def _mixed(text: str) -> bool:
    """Whether it looks drawn at random. Made-up keys repeat themselves."""
    counts, size = Counter(text), len(text)
    spread = -sum(n / size * math.log2(n / size) for n in counts.values())
    return spread > (2.9 if re.fullmatch(r"[0-9a-f]+", text) else 3.6)


def sum_fits(body: str) -> bool:
    """GitHub and npm end a key with a sum of the rest, so a made-up one is told for certain."""
    left, sums = zlib.crc32(body[:30].encode()), ""
    while left:
        left, digit = divmod(left, 62)
        sums = _DIGITS[digit] + sums
    return len(body) == 36 and sums.rjust(6, "0") == body[30:]


def _whole(block: str) -> bool:
    """Whether a private key can be read: a sample in a guide is cut short, or has a few letters
    changed. One with a password of its own opens nothing by itself."""
    if "ENCRYPTED" in block:
        return False
    block = re.sub(r"[\"']\s*\+\s*[\"']", "", block)  # "…" + "…"
    inner = re.sub(r"-----[A-Z -]+-----|\\[nr]|[^A-Za-z0-9+/=]", "", block)
    try:
        body = base64.b64decode(inner, validate=True)
    except ValueError:
        return False
    if body.startswith(b"openssh-key-v1\0"):
        return b"none" in body[:40]
    long = {0x81: 1, 0x82: 2}.get(body[1], 0) if len(body) > 40 and body[0] == 0x30 else None
    if long is None:
        return False
    size = int.from_bytes(body[2 : 2 + long], "big") if long else body[1]
    return size + 2 + long == len(body)


def real(name: str, body: str) -> bool:
    if name == "private":
        return _whole(body)
    if name == "github" and len(body) == 36:
        return sum_fits(body)
    return not _PRETEND.search(body) and _AZURITE not in body and _mixed(body)


def public(text: str, at: int) -> bool:
    """Google keys that are made to be in a page or an app: they only say which project it is."""
    return bool(_PUBLIC.search(text[max(0, at - NEAR) : at + NEAR]))
