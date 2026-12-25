"""What is asked of a registry about one package. When its page names no licence, the licence
file inside the package is read."""

from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import replace

from deprecify.known_apis import MAVEN, NPM, PYPI
from deprecify.licences import UNKNOWN
from deprecify.licences.texts import FILE, one
from deprecify.registry import maven, npm, pypi
from deprecify.registry.archive import wheel
from deprecify.registry.model import About
from deprecify.registry.pypi import Get
from deprecify.registry.unpack import BROKEN, tarred, text

READ = {PYPI: pypi, NPM: npm, MAVEN: maven}
_INFO = re.compile(r"\.dist-info/(licenses/)?([^/]+)$")


def _of_wheel(get: Get, name: str, version: str) -> list[str]:
    archive = wheel(get, name, version)
    files = archive.namelist() if archive else []
    named = [f for f in files if (at := _INFO.search(f)) and FILE.match(at[2])]
    return [text(archive, file) for file in named]


def _licence_at_the_top(path: str) -> bool:
    return path.count("/") == 1 and bool(FILE.match(path.partition("/")[2]))


def _of_tarball(get: Get, name: str, version: str) -> list[str]:
    body = npm.tarball(get, name, version)
    if body is None:
        return []
    return [said for _, said in tarred(body, _licence_at_the_top)]


_TEXTS = {PYPI: _of_wheel, NPM: _of_tarball}


def _sure(get: Get, ecosystem: str, name: str, version: str, about: About | None) -> About | None:
    if about is None or about.licence:
        return about
    if ecosystem not in _TEXTS:
        return replace(about, licence=UNKNOWN)
    try:
        return replace(about, licence=one(_TEXTS[ecosystem](get, name, version)) or UNKNOWN)
    except BROKEN:
        return about  # it's asked again the next time


def about(ecosystem: str, name: str, version: str) -> Callable:
    def ask(get: Get) -> About | None:
        return _sure(get, ecosystem, name, version, READ[ecosystem].about(get, name, version))

    return ask


def newest(ecosystem: str, name: str) -> Callable:
    def ask(get: Get) -> tuple[str, About] | None:
        found = READ[ecosystem].newest(get, name)
        return found and (found[0], _sure(get, ecosystem, name, *found))

    return ask
