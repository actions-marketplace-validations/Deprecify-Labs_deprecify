"""PyPI's JSON pages: one for a version, and one for a package, which names its newest."""

from __future__ import annotations

import json
import re
from collections.abc import Callable
from urllib.parse import quote

from deprecify.advisories.data import normal
from deprecify.known_apis import PYPI
from deprecify.licences import from_python
from deprecify.registry.model import About

HOST = "pypi.org"
Get = Callable[..., bytes | None]  # web.get, or a test's stand-in for it
_NAME = re.compile(r"^\s*([A-Za-z0-9][\w.-]*)")
_EXTRA = re.compile(r"""extra\s*==""")


def needs(lines: list[str]) -> tuple[tuple[str, ...], tuple[str, ...]]:
    """(always, only with an extra), from lines such as "PySocks>=1.5; extra == 'socks'"."""
    always, extra = [], []
    for line in lines:
        if found := _NAME.match(line):
            wanted = extra if _EXTRA.search(line.partition(";")[2]) else always
            wanted.append(normal(PYPI, found[1]))
    return tuple(dict.fromkeys(always)), tuple(dict.fromkeys(extra))


def _about(info: dict) -> About:
    licence = from_python(info.get("license_expression") or "", info.get("license") or "",
                          info.get("classifiers") or [])  # fmt: skip
    return About(licence, *needs(info.get("requires_dist") or []))


def about(get: Get, name: str, version: str) -> About | None:
    body = get(HOST, f"/pypi/{quote(name, safe='')}/{quote(version, safe='')}/json")
    return None if body is None else _about(json.loads(body)["info"])


def newest(get: Get, name: str) -> tuple[str, About] | None:
    """The newest version that isn't a preview, as PyPI's own page shows it."""
    body = get(HOST, f"/pypi/{quote(name, safe='')}/json")
    if body is None:
        return None
    info = json.loads(body)["info"]
    return info["version"], _about(info)
