"""Take a package out of a manifest."""

from __future__ import annotations

import re

from deprecify.fix.upgrade.step import Step
from deprecify.known_apis import NPM, PYPI
from deprecify.migrate.manifests import spelled

# A line of requirements.txt, with the lines it goes on with ("\" at the end, for hashes)
_LINE = r"(?im)^[ \t]*{name}(?:\[[^\]\n]*\])?(?![\w.-])(?:\\\n|[^\n])*(?:\n|\Z)"
# "openai>=1", with the comma and the space around it: on a line of its own, or in a row
_OWN_LINE = (
    r"""(?im)^[ \t]*["']{name}(?:\[[^\]\n]*\])?(?![\w.-])[^"'\n]*["'],?[ \t]*(?:#[^\n]*)?\n"""
)
_IN_ROW = r"""(?i)["']{name}(?:\[[^\]\n]*\])?(?![\w.-])[^"'\n]*["']\s*,\s*"""
_LAST = r"""(?i)\s*,\s*["']{name}(?:\[[^\]\n]*\])?(?![\w.-])[^"'\n]*["'](?=\s*\])"""
_TABLE = r"(?im)^{name}\s*=[^\n]*(?:\n|\Z)"  # Poetry and Pipenv
_POETRY = re.compile(r"(?ms)^\[tool\.poetry\.[^\]\n]*dependencies\][^\n]*\n.*?(?=^\[|\Z)")
_NPM_TABLE = re.compile(r'"(?:d|devD|optionalD)ependencies"\s*:\s*\{[^{}]*\}')


def _python(text: str, file: str, name: str) -> str:
    loose = spelled(name)
    if file.endswith((".txt", ".in", "setup.cfg")):
        return re.sub(_LINE.format(name=loose), "", text)
    if file == "Pipfile":
        return re.sub(_TABLE.format(name=loose), "", text)
    if file != "pyproject.toml":
        return text
    for pattern in (_OWN_LINE, _IN_ROW, _LAST):
        text = re.sub(pattern.format(name=loose), "", text)
    table = _TABLE.format(name=loose)  # only there: a script can have the same name
    return _POETRY.sub(lambda part: re.sub(table, "", part[0]), text)


def _npm(text: str, name: str) -> str:
    entry = rf'"{re.escape(name)}"\s*:\s*"[^"\n]*"'

    def take(table: re.Match) -> str:
        middle = re.sub(rf"\s*{entry}\s*,", "", table[0])
        return re.sub(rf"\s*,\s*{entry}|{entry}", "", middle)

    return _NPM_TABLE.sub(take, text)


def remove(text: str, file: str, step: Step) -> str:
    """`text` without the package, or unchanged when this file doesn't name it."""
    name = file.rpartition("/")[2]
    if step.ecosystem == PYPI:
        return _python(text, name, step.name)
    return _npm(text, step.name) if step.ecosystem == NPM and name == "package.json" else text
