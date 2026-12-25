"""What an npm package offers: every name that any of its files exports. A name that is in
none of them is gone for certain; which file it's imported from isn't checked."""

from __future__ import annotations

import re

from deprecify.registry import npm
from deprecify.registry.pypi import Get
from deprecify.registry.unpack import tarred

MOST = 60_000_000  # bytes of source read
_SAID = re.compile(
    r"\bexport\s+(?:declare\s+)?(?:default\s+)?(?:abstract\s+)?(?:async\s+)?"
    r"(?:class|function\*?|const|let|var|enum|interface|type|namespace|module)\s+(?:enum\s+)?([\w$]+)"
    r"|\bexports\.([\w$]+)\s*="
    r"|defineProperty\(\s*(?:module\.)?exports\s*,\s*[\"']([\w$]+)[\"']"
)
_BRACES = re.compile(
    r"\bexport\s*(?:type\s*)?\{([^}]*)\}|module\.exports\s*=\s*\{([^{}]*)\}|__export\([\w$]+,\s*\{(.*?)\n\}\)",
    re.S,
)


def _names(text: str) -> set[str]:
    found = {name for match in _SAID.finditer(text) for name in match.groups() if name}
    for match in _BRACES.finditer(text):
        for part in (match[1] or match[2] or match[3] or "").split(","):
            last = re.split(r"\s+as\s+", part.strip().removeprefix("type "))[-1]
            if name := re.match(r"\s*([\w$]+)", last):
                found.add(name[1])
    return found


class Tarball:
    def __init__(self, body: bytes) -> None:
        self.offers: set[str] = set()
        types, sources, read = set(), set(), 0
        code = (".js", ".cjs", ".mjs", ".ts", ".mts", ".cts")
        for name, text in tarred(body, lambda name: name.endswith(code), MOST):
            read += len(text)
            if read > MOST:
                raise ValueError("the package is too big to compare")
            (types if ".d." in name else sources).update(_names(text))
        self.offers = types | sources

    def has(self, name: str) -> bool | None:
        return name in self.offers if self.offers else None


def tarball(get: Get, name: str, version: str) -> Tarball | None:
    body = npm.tarball(get, name, version)
    return Tarball(body) if body else None
