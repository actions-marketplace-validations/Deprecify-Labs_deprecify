"""The proper name of a licence, from the many ways that packages write one."""

from __future__ import annotations

import re
import tomllib
from functools import cache
from importlib import resources

from deprecify.licences.expression import base, leaves, parse, written
from deprecify.licences.texts import by_text

UNKNOWN = "Unknown"
_DROPPED = {"the", "license", "licence", "licenses", "licensed", "under", "version", "software"}
_DROPPED |= {"a", "v"}
_OLD = re.compile(r"-with-classpath-exception\b", re.I)  # SPDX's own older way to write it
_VERSION = re.compile(r"\bv\.?\s?(?=\d)")  # "v2.0", "v. 2.0" and "v 2.0" are 2.0
_LIKE_SPDX = re.compile(r"^(LicenseRef-|[A-Za-z]+[\w.]*-[\w.-]*\d)[\w.+-]*$")
_EXCEPTION = re.compile(r"^[\w.+-]+$")
LONG = 200  # more letters than a name has: it's the whole text


@cache
def _names() -> dict[str, str]:
    text = (resources.files("deprecify.licences") / "names.toml").read_text(encoding="utf-8")
    return {_short(name): proper for name, proper in tomllib.loads(text)["names"].items()}


@cache
def _ids() -> dict[str, str]:
    """Every name that kinds.toml knows, by its small letters."""
    from deprecify.licences.kinds import kinds

    return {name.lower(): name for kind in kinds().values() for name in kind.ids}


def _short(text: str) -> str:
    words = _VERSION.sub("", re.sub(r"[^a-z0-9.+]+", " ", text.lower())).split()
    return " ".join(w.strip(".") for w in words if w.strip(".") and w not in _DROPPED)


def _leaf(name: str) -> str:
    """One name inside an expression, with the letters SPDX uses. A name that isn't in our list
    stays as it is: it's still what the package says."""
    main, _, extra = name.partition(" WITH ")
    known = _ids().get(base(main).lower())
    if known is None:
        return main if _LIKE_SPDX.match(main) else ""
    ending = main[len(base(main)) :].lower()
    ending = "-or-later" if ending == "+" else ending
    return f"{known}{ending}" + (f" WITH {extra}" if extra and _EXCEPTION.match(extra) else "")


def _expression(text: str) -> str:
    tree = parse(re.sub(r"\s*[/,|]\s*", " OR ", text) if " " not in text.strip() else text)
    if tree is None or not all(_leaf(name) for name in leaves(tree)):
        return ""

    def tidy(node):
        return _leaf(node) if isinstance(node, str) else (node[0], tidy(node[1]), tidy(node[2]))

    return written(tidy(tree))


def proper(text: str) -> str:
    """ "The MIT License (MIT)" is "MIT". Text that says nothing we know gives ""."""
    text = _OLD.sub(" WITH Classpath-exception-2.0", text.strip().strip('"').strip())
    if not text or text.upper() in ("UNKNOWN", "NONE", "N/A", "OTHER", "SEE LICENSE IN LICENSE"):
        return ""
    if text.lower().startswith(("http://", "https://")):
        return _address(text.lower())
    if len(text) > LONG:
        return by_text(text)
    return _expression(text) or _names().get(_short(text), "") or _pair(text)


def _pair(text: str) -> str:
    """ "MIT or Apache 2.0", "BSD and MIT": two names in plain words."""
    for word in (" or ", " and "):
        parts = re.split(word, text, flags=re.I)
        if len(parts) == 2 and all(named := [_names().get(_short(p), "") for p in parts]):
            return f" {word.strip().upper()} ".join(named)
    return ""


def _address(url: str) -> str:
    """Some packages only give a link, such as opensource.org/licenses/MIT."""
    last = re.sub(r"\.(html?|txt|php)$", "", url.rstrip("/")).rpartition("/")[2]
    if "apache.org/licenses/license-2" in url:
        return "Apache-2.0"
    return _ids().get(last, "") or _names().get(_short(last), "")
