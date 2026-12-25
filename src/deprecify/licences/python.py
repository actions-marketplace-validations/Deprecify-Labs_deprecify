"""The licence of a Python package, which can say it in three places that don't always agree."""

from __future__ import annotations

from deprecify.licences.names import proper

_CLASSIFIER = "License :: "


def from_classifiers(classifiers: list[str]) -> str:
    """PyPI's own list of licences. More than one means that all of them may apply."""
    said = []
    for line in classifiers:
        if line.startswith(_CLASSIFIER):
            name = line.removeprefix(_CLASSIFIER).removeprefix("OSI Approved").removeprefix(" :: ")
            said.append(proper(name))
    return " AND ".join(dict.fromkeys(filter(None, said)))


def from_python(expression: str, field: str, classifiers: list[str]) -> str:
    """What a Python package says, in the order it can be trusted. The classifier "BSD License"
    doesn't say which one, so a clearer name in the field wins."""
    if expression and (said := proper(expression)):
        return said
    listed, named = from_classifiers(classifiers), proper(field or "")
    if named and (not listed or listed in named or listed in ("BSD", "GPL", "LGPL", "AGPL")):
        return named
    return named if " AND " in listed and named else listed or named
