"""The licence that a licence file holds, told by its own words. Only a file with one licence in
it counts: a list of other people's licences says nothing about the package."""

from __future__ import annotations

import re
import tomllib
from functools import cache
from importlib import resources

FILE = re.compile(r"^(licen[cs]e|copying|unlicen[cs]e)([-_.](md|txt|rst|mit|apache|bsd))?$", re.I)
_MORE = ("commons clause", "additional terms and conditions", "additional conditions")
_HOLDS = {  # a licence whose text also has another one's words in it
    "BSD-3-Clause": {"BSD-2-Clause"},
    "AGPL": {"GPL", "LGPL"},
    "LGPL": {"GPL"},
    "GPL": {"LGPL", "AGPL"},  # it names both at its end
}
_GNU = re.compile(
    r"gnu (affero |lesser |library |)general public license,? version (\d)(?:\.(\d))?"
)
_FAMILY = {"affero ": "AGPL", "lesser ": "LGPL", "library ": "LGPL", "": "GPL"}


@cache
def _phrases() -> dict[str, str]:
    text = (resources.files("deprecify.licences") / "names.toml").read_text(encoding="utf-8")
    return tomllib.loads(text)["texts"]


def _plain(text: str) -> str:
    return " ".join(re.sub(r"[*#=_>`]+", " ", text.lower()).split())


def by_text(text: str) -> str:
    """ "" when it isn't one licence that we know, word for word."""
    plain = _plain(text)
    if any(word in plain for word in _MORE):
        return ""
    if gnu := _GNU.search(plain[:300]):  # its title; a licence that only names one has it later
        return f"{_FAMILY[gnu[1]]}-{gnu[2]}.{gnu[3] or 0}"
    found = {name for words, name in _phrases().items() if words in plain}
    for name in tuple(found):
        found -= _HOLDS.get(name, set())
    return found.pop() if len(found) == 1 else ""


def one(texts: list[str]) -> str:
    """The licence of a package with these licence files, when they all say the same."""
    said = {by_text(text) for text in texts}
    return said.pop() if len(said) == 1 else ""
