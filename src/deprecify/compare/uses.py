"""The names of a package that the code uses: `openai.ChatCompletion`, `{ Storage }`."""

from __future__ import annotations

import ast
import re
from collections import defaultdict
from pathlib import Path

from deprecify import textfile
from deprecify.known_apis import NPM, PYPI

Places = dict[str, list[tuple[str, int]]]  # name -> [(file, line), ...]


class _Python(ast.NodeVisitor):
    """Follows `import a.b as c` and `from a import b` to the names used under them."""

    def __init__(self, modules: tuple[str, ...], file: str, found: Places) -> None:
        self._modules, self._file, self._found = modules, file, found
        self._stands: dict[str, str] = {}  # a name in this file -> what it stands for

    def _ours(self, name: str) -> bool:
        return any(name == m or name.startswith(f"{m}.") for m in self._modules)

    def _keep(self, name: str, line: int) -> None:
        if self._ours(name):
            self._found[name].append((self._file, line))

    def visit_Import(self, node: ast.Import) -> None:
        for item in node.names:
            if self._ours(item.name) or any(m.startswith(f"{item.name}.") for m in self._modules):
                self._keep(item.name, node.lineno)
                top = item.name.partition(".")[0]
                self._stands[item.asname or top] = item.name if item.asname else top

    def visit_ImportFrom(self, node: ast.ImportFrom) -> None:
        if node.level or not node.module:
            return
        for item in node.names:
            name = node.module if item.name == "*" else f"{node.module}.{item.name}"
            self._keep(name, node.lineno)
            if self._ours(name) and item.name != "*":
                self._stands[item.asname or item.name] = name

    def visit_Attribute(self, node: ast.Attribute) -> None:
        way, at = [node.attr], node.value
        while isinstance(at, ast.Attribute):
            way.append(at.attr)
            at = at.value
        if isinstance(at, ast.Name) and at.id in self._stands:
            self._keep(".".join([self._stands[at.id], *reversed(way)]), node.lineno)
        else:
            self.generic_visit(node)


_BRACES = re.compile(
    r"(?:import|export)\s+(?:type\s+)?(?:[\w$]+\s*,\s*)?\{([^}]*)\}\s*from\s*[\"']([^\"']+)[\"']"
)
_TAKEN = re.compile(
    r"(?:const|let|var)\s*\{([^}]*)\}\s*=\s*(?:await\s+)?(?:require|import)\s*\(\s*[\"']([^\"']+)[\"']"
)


def _scripts(text: str, package: str, file: str, found: Places) -> None:
    for pattern in (_BRACES, _TAKEN):
        for match in pattern.finditer(text):
            if match[2] != package and not match[2].startswith(f"{package}/"):
                continue
            line = text.count("\n", 0, match.start()) + 1
            for part in re.sub(r"//[^\n]*|/\*.*?\*/", "", match[1]).split(","):
                name = re.split(r"\s+as\s+|:", part.strip().removeprefix("type "))[0].strip()
                if re.fullmatch(r"[\w$]+", name) and name != "default":
                    found[name].append((file, line))


def _java(text: str, file: str, found: Places) -> None:
    for match in re.finditer(r"^\s*import\s+(static\s+)?([\w.]+?)(\.\*)?\s*;", text, re.M):
        name = match[2].rpartition(".")[0] if match[1] and not match[3] else match[2]
        if not match[3] or match[1]:
            found[name].append((file, text.count("\n", 0, match.start(2)) + 1))


def uses(root: Path, ecosystem: str, modules: tuple[str, ...], files: list[str]) -> Places:
    """`files`: the ones that import the package. `modules`: the names it's imported by."""
    found: Places = defaultdict(list)
    for file in files:
        try:
            text = textfile.read(root / file)
            if ecosystem == PYPI:
                _Python(modules, file, found).visit(ast.parse(text))
            elif ecosystem == NPM:
                _scripts(text, modules[0], file, found)
            else:
                _java(text, file, found)
        except (OSError, ValueError, SyntaxError, RecursionError):
            continue
    return dict(found)
