"""What a kind of licence asks, and the result for your app: allowed, needs a look or conflict."""

from __future__ import annotations

import tomllib
from dataclasses import dataclass
from functools import cache
from importlib import resources

from deprecify.known_apis import NPM
from deprecify.licences.expression import base, leaves, parse
from deprecify.licences.rules import WEBSITE, Rules

ALLOWED, LOOK, CONFLICT = RESULTS = ("allowed", "look", "conflict")
_SOFTER = {
    "Classpath-exception-2.0", "GCC-exception-3.1", "Font-exception-2.0", "Qt-GPL-exception-1.0",
}  # fmt: skip
# ^ with one of these, the GPL asks no more of an app than a library's licence does

_OWN = {"allow": ALLOWED, "review": LOOK, "block": CONFLICT}


@dataclass(frozen=True)
class Kind:
    id: str
    title: str
    ids: list[str]
    can: str
    must: dict[str, str]
    result: dict[str, str]


@cache
def kinds() -> dict[str, Kind]:
    text = (resources.files("deprecify.licences") / "kinds.toml").read_text(encoding="utf-8")
    return {name: Kind(name, **table) for name, table in tomllib.loads(text).items()}


@cache
def _by_name() -> dict[str, Kind]:
    return {name: kind for kind in kinds().values() for name in kind.ids}


def kind(name: str) -> Kind:
    """The kind of one licence: "GPL-2.0-only WITH Classpath-exception-2.0" is a library's."""
    main, _, extra = name.partition(" WITH ")
    found = _by_name().get(base(main), kinds()["unknown"])
    return kinds()["library"] if found.id == "sharing" and extra in _SOFTER else found


def _one(name: str, rules: Rules, ecosystem: str) -> str:
    for said in (name, base(name)):
        if said in rules.own:
            return _OWN[rules.own[said]]
    found = kind(name)
    if found.id == "sharing" and rules.audience == WEBSITE and ecosystem == NPM:
        return LOOK  # a package for JavaScript may run in the browser, and that is giving it out
    return found.result[rules.audience]


def _weigh(tree, rules: Rules, ecosystem: str) -> tuple[int, str]:
    """(the result, the licence that decides it). With OR you choose, so the best one counts;
    with AND they all apply, so the worst one does."""
    if isinstance(tree, str):
        return RESULTS.index(_one(tree, rules, ecosystem)), tree
    pick = min if tree[0] == "OR" else max
    return pick((_weigh(side, rules, ecosystem) for side in tree[1:]), key=lambda found: found[0])


def judge(licence: str, rules: Rules, *, ecosystem: str = "", dev: bool = False) -> tuple[str, str]:
    """(the result, the licence that decides it). `dev`: a tool that isn't part of the app, so
    nobody gets a copy of it."""
    if licence in rules.own:
        return _OWN[rules.own[licence]], licence
    tree = parse(licence) or "Unknown"
    rank, decides = _weigh(tree, rules, ecosystem)
    if dev and not any(name in rules.own for name in leaves(tree)):
        return ALLOWED, decides
    return RESULTS[rank], decides
