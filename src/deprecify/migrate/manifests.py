"""Move a requirement in a manifest to another version range."""

from __future__ import annotations

import re
from collections.abc import Callable

LOCKFILES = ("poetry.lock", "uv.lock", "Pipfile.lock", "pdm.lock", "requirements.lock",
             "package-lock.json", "yarn.lock", "pnpm-lock.yaml", "bun.lock")  # fmt: skip

# Each pattern has three groups: what stays before the range, the range, what stays after it.
# requirements.txt: `openai==0.28.1`, `openai[datalib]>=0.27 ; python_version > "3.8"`
_REQUIREMENT = r"(?im)^(\s*{name}(?:\[[^\]\n]*\])?)(\s*[<>=!~^][^;#\n]*?)?(?=\s*(?:;|#|$))()"
# pyproject.toml, PEP 621 list, and setup.py: "openai>=0.27,<1",
_PEP621 = r"""(?im)(["']{name}(?:\[[^\]\n]*\])?)(\s*[<>=!~^][^"';\n]*)(?=["';])()"""
# pyproject.toml, Poetry table: openai = "^0.27.1" or openai = {{version = "^0.27"}}
_POETRY = (
    r"""(?im)^(\s*["']?{name}["']?\s*=\s*(?:\{{[^}}\n]*version\s*=\s*)?["'])([^"'\n]*)(["'])"""
)
# package.json: "openai": "^3.3.0", and only in the tables that hold dependencies, because
# "scripts" and others can have a key with the same name
_NPM = r'("{name}"\s*:\s*")([^"\n]*)(")'
_NPM_TABLE = re.compile(r'"(?:d|devD|peerD|optionalD)ependencies"\s*:\s*\{[^{}]*\}')

Spec = str | Callable[[str], str | None]


def spelled(name: str) -> str:
    """A pattern for a Python package's name: PyPI treats -, _ and . as the same."""
    return "[-_.]".join(re.escape(part) for part in re.split(r"[-_.]", name))


def _put(pattern: str, name: str, spec: Spec, text: str) -> str:
    def change(found: re.Match) -> str:
        new = spec if isinstance(spec, str) else spec((found[2] or "").strip())
        return found[0] if new is None else found[1] + new + found[3]

    return re.sub(pattern.format(name=name), change, text)


def set_requirement(text: str, file: str, package: str, spec: Spec) -> str:
    """`text` with every requirement on `package` moved to `spec`, such as ">=1,<2". `spec`
    can also be a function: it gets the range written now, and gives the new one, or None to
    leave it."""
    if file.endswith("package.json"):
        name = re.escape(package)
        return _NPM_TABLE.sub(lambda table: _put(_NPM, name, spec, table[0]), text)
    name = spelled(package)
    if file.endswith((".txt", ".in")):
        return _put(_REQUIREMENT, name, spec, text)
    if file.endswith("Pipfile"):  # the same table as Poetry's: openai = "~=0.27"
        return _put(_POETRY, name, spec, text)
    if file.endswith("pyproject.toml"):
        return _put(_POETRY, name, spec, _put(_PEP621, name, spec, text))
    return text
