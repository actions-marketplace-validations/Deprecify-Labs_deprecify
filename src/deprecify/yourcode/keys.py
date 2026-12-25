"""Secret keys, told by the form that each kind has, and `mask()`, which hides them. Everything
that shows code goes through `mask()`, so a key that is found is never repeated in full."""

from __future__ import annotations

import re
import tomllib
from collections.abc import Iterator
from dataclasses import dataclass
from functools import cache
from importlib import resources

from deprecify.yourcode.key_real import NEAR, public, real, sum_fits

_AWS_SECRET = re.compile(r"(?<![A-Za-z0-9/+])[A-Za-z0-9/+]{40}(?![A-Za-z0-9/+=])")


@dataclass(frozen=True)
class Kind:
    name: str
    title: str
    start: tuple[str, ...]
    form: re.Pattern
    show: int
    page: str


@dataclass(frozen=True)
class Key:
    kind: Kind
    begins: int
    ends: int
    shown: str  # such as "sk_live_…"
    real: bool  # False for one that was clearly made up, such as sk_live_XXXXXXXX
    sure: bool = False  # its sum fits, so somebody was really given it


@cache
def kinds() -> dict[str, Kind]:
    text = (resources.files("deprecify.yourcode") / "keys.toml").read_text(encoding="utf-8")
    return {name: Kind(name, row["title"], tuple(row["start"]), re.compile(row["form"]),
                       row["show"], row["page"])
            for name, row in tomllib.loads(text).items()}  # fmt: skip


def find(text: str) -> Iterator[Key]:
    for kind in kinds().values():
        if not any(start in text for start in kind.start):
            continue
        for found in kind.form.finditer(text):
            begins, ends = found.span()
            shown = text[begins : begins + kind.show] + "…"
            if kind.name != "aws":
                body = found[0][kind.show :]
                true = real(kind.name, body) and not (
                    kind.name == "google" and public(text, begins)
                )
                yield Key(kind, begins, ends, shown, true, sum_fits(body))
                continue
            near = max(0, begins - NEAR)  # its name alone opens nothing: look for the secret
            for half in _AWS_SECRET.finditer(text, near, ends + NEAR):
                yield Key(kind, *half.span(), shown, real(kind.name, found[0][4:] + half[0]))
            yield Key(kind, begins, ends, shown, False)


def mask(text: str) -> str:
    """`text` with every key hidden, also a made-up one, and with the same number of lines."""
    for key in sorted(find(text), key=lambda key: key.begins, reverse=True):
        lines = "\n" * text.count("\n", key.begins, key.ends)
        text = f"{text[: key.begins]}{key.shown}{lines}{text[key.ends :]}"
    return text
