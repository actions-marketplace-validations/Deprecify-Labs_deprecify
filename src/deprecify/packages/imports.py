"""Which files import what. The scanner calls this with every source file it reads, so the
code is read once. Reading the text is enough here: it says "used", never how."""

from __future__ import annotations

import re
from collections import defaultdict

from deprecify.known_apis import MAVEN, NPM, PYPI

LANGUAGE = {"Python": PYPI, "JavaScript": NPM, "TypeScript": NPM, "Java": MAVEN}

# Strings and comments come first, so an import written inside one is passed over.
_PYTHON = re.compile(
    r'"""[\s\S]*?"""|\'\'\'[\s\S]*?\'\'\'|"(?:[^"\\\n]|\\.)*"|\'(?:[^\'\\\n]|\\.)*\'|#[^\n]*'
    r"|^[ \t]*(?:from[ \t]+([A-Za-z_][\w.]*)[ \t]+import\b|import[ \t]+([A-Za-z_][^\n#;]*))",
    re.M,
)
_SCRIPT = re.compile(
    r"""(?:\bfrom|\bimport|\brequire\s*\(|\bimport\s*\(|\brequire\.resolve\s*\()\s*"""
    r"""["']([^"'\n]+)["']"""
)
_JAVA = re.compile(r"^[ \t]*import[ \t]+(?:static[ \t]+)?([\w.]+)", re.M)


# Names that many packages share: `from google.cloud import storage` is google-cloud-storage
_SHARED = ("google", "azure", "zope", "sphinxcontrib", "jaraco", "opentelemetry", "llama_index")
_NAMES = re.compile(r"[ \t]*(\([^)]*\)|[^\n]*)")


def _python(text: str):
    for found in _PYTHON.finditer(text):
        if found[1]:
            yield found.start(), found[1]
            if found[1].split(".")[0] in _SHARED:
                for part in _NAMES.match(text, found.end())[1].strip("()").split(","):
                    if name := re.match(r"(?:\s|#[^\n]*\n)*(\w+)", part):
                        yield found.start(), f"{found[1]}.{name[1]}"
        elif found[2]:
            for part in found[2].split(","):
                name = part.split()[0] if part.split() else ""
                if re.fullmatch(r"[\w.]+", name):
                    yield found.start(), name


def _script(text: str):
    for found in _SCRIPT.finditer(text):
        name = found[1]
        if name.startswith((".", "/", "node:", "#", "~", "@/", "http")):
            continue
        parts = name.split("/")
        yield found.start(), "/".join(parts[:2] if name.startswith("@") else parts[:1])


def _java(text: str):
    return ((found.start(), found[1]) for found in _JAVA.finditer(text))


_READ = {PYPI: _python, NPM: _script, MAVEN: _java}


class ImportFinder:
    """A `scan` hook: {(registry, module): [(file, line), ...]}."""

    def __init__(self) -> None:
        self.found: dict[tuple[str, str], list[tuple[str, int]]] = defaultdict(list)

    def __call__(self, text: str, file: str, language: str) -> None:
        ecosystem = LANGUAGE.get(language)
        if ecosystem is None:
            return
        line = 1
        last = 0
        for start, name in _READ[ecosystem](text):
            line += text.count("\n", last, start)
            last = start
            self.found[ecosystem, name].append((file, line))
