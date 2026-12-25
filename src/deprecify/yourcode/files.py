"""Every text file of a project that can hold a key: settings, notebooks and scripts too, not only
the languages that Deprecify reads."""

from __future__ import annotations

import os
from collections.abc import Iterator
from pathlib import Path

from deprecify.scanner.files import SKIP_DIRS, excluded

MOST = 1_000_000  # bytes
_NOT_TEXT = (
    ".png", ".jpg", ".jpeg", ".gif", ".webp", ".ico", ".bmp", ".tiff", ".svg", ".pdf", ".psd",
    ".mp3", ".mp4", ".mov", ".wav", ".webm", ".ogg", ".woff", ".woff2", ".ttf", ".otf", ".eot",
    ".zip", ".gz", ".tgz", ".bz2", ".xz", ".7z", ".jar", ".war", ".class", ".pyc", ".so", ".dll",
    ".dylib", ".exe", ".bin", ".onnx", ".pt", ".pkl", ".npy", ".parquet", ".arrow", ".sqlite",
    ".db", ".map", ".snap", ".min.js", ".min.css", ".lock", ".sum", ".po", ".pot", ".csv", ".tsv",
)  # fmt: skip
_LOCKS = {"package-lock.json", "npm-shrinkwrap.json", "pnpm-lock.yaml", "yarn.lock"}
_PRIVATE = (".pem", ".key", ".tfvars", ".p8", ".netrc", ".pypirc", ".npmrc")


def _keeps_keys(name: str) -> bool:
    """Files that are made to hold keys. They're only a problem when Git has them."""
    return name.startswith(".env") or name.endswith(_PRIVATE) or "credentials" in name


def _names(root: Path, known: set[str] | None, skip: tuple[str, ...]) -> Iterator[str]:
    """The files that Git has (`known`). A key in another file hasn't left this computer. Without
    Git, every file but those that are made to hold keys."""
    for folder, folders, names in os.walk(root):
        here = Path(folder).relative_to(root).as_posix()
        prefix = "" if here == "." else here + "/"
        folders[:] = sorted(
            f for f in folders if f not in SKIP_DIRS and not excluded(prefix + f, f, skip)
        )
        for name in sorted(names):
            low, file = name.lower(), prefix + name
            theirs = file in known if known is not None else not _keeps_keys(low)
            if theirs and not low.endswith(_NOT_TEXT) and low not in _LOCKS:
                yield from () if excluded(file, name, skip) else (file,)


def having(
    root: Path, known: set[str] | None, words: list[str], skip: tuple[str, ...]
) -> Iterator[tuple[str, str]]:
    """(path, text) of each file that has one of `words` in it."""
    wanted = [word.encode() for word in words]
    for file in _names(root, known, skip):
        path = root / file
        try:
            if path.is_symlink() or not 0 < path.stat().st_size <= MOST:
                continue
            body = path.read_bytes()
        except OSError:
            continue
        if any(word in body for word in wanted) and b"\0" not in body[:4000]:
            yield file, body.decode("utf-8", errors="replace")
