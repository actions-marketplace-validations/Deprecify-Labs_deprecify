"""The files that Git has, read from its index. Git itself isn't run: a scan works without it, and
a cloned repository's settings can make git run things."""

from __future__ import annotations

import struct
from pathlib import Path

from deprecify.audit.repo import git_folder

_FIXED = 62  # bytes of an entry before its name
_LONG = 0x4000  # an entry with two more bytes of flags


def _names(body: bytes) -> set[str]:
    kind, version, count = struct.unpack(">4sII", body[:12])
    if kind != b"DIRC" or version not in (2, 3, 4):
        raise ValueError("not an index that we can read")
    found, at, last = set(), 12, b""
    for _ in range(count):
        flags = struct.unpack(">H", body[at + 60 : at + 62])[0]
        start = at + _FIXED + (2 if version >= 3 and flags & _LONG else 0)
        if version == 4:  # each name is written as what differs from the one before
            cut, shift = 0, True
            while shift:
                byte = body[start]
                cut, shift, start = (cut << 7) | (byte & 0x7F), byte & 0x80, start + 1
                cut += 1 if shift else 0
            end = body.index(b"\0", start)
            last = last[: len(last) - cut] + body[start:end]
            at = end + 1
        else:
            end = body.index(b"\0", start)
            last = body[start:end]
            at += (end - at + 8) // 8 * 8
        found.add(last.decode("utf-8", errors="replace"))
    return found


def tracked(root: Path) -> set[str] | None:
    """Paths relative to `root`; None when there's no Git, or its index can't be read."""
    git = git_folder(root)
    if git is None:
        return None
    try:
        names = _names((git / "index").read_bytes())
        top = next(f for f in (root, *root.parents) if (f / ".git").exists())
    except (OSError, ValueError, IndexError, struct.error, StopIteration):
        return None
    prefix = root.relative_to(top).as_posix() + "/" if root != top else ""
    return {name.removeprefix(prefix) for name in names if name.startswith(prefix)}
