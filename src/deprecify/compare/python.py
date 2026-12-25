"""What a wheel offers, from its source: whether a name such as `openai.ChatCompletion` is
there. True, False, or None when only running the package would tell."""

from __future__ import annotations

import ast
import zipfile

from deprecify.registry.unpack import text as text_of

MOST = 5_000_000  # bytes: a bigger file isn't source that a person wrote
_LAZY = ("__getattr__", "_LazyModule", "lazy_import", "lazy_loader", "sys.modules[__name__]")


def _given(node: ast.AST) -> set[str]:
    """The names that one statement gives to a module."""
    match node:
        case ast.FunctionDef(name=name) | ast.AsyncFunctionDef(name=name) | ast.ClassDef(name=name):
            return {name}
        case ast.Name(id=name, ctx=ast.Store()):
            return {name}
        case ast.Import(names=names) | ast.ImportFrom(names=names):
            return {item.asname or item.name.partition(".")[0] for item in names}
    return set()


class Wheel:
    def __init__(self, archive: zipfile.ZipFile) -> None:
        self._archive, self._names = archive, set(archive.namelist())
        self._folders = {name.rpartition("/")[0] for name in self._names}
        self._trees: dict[str, tuple[ast.Module | None, str]] = {}

    def _file(self, module: str) -> str:
        """The file of a module: its types when it ships them, else its source."""
        path = module.replace(".", "/")
        ways = (f"{path}/__init__.pyi", f"{path}.pyi", f"{path}/__init__.py", f"{path}.py")
        return next((way for way in ways if way in self._names), "")

    def _built(self, module: str) -> bool:
        """It is compiled, so there is no source to read."""
        path = module.replace(".", "/") + "."
        return any(n.startswith(path) and n.endswith((".so", ".pyd")) for n in self._names)

    def _tree(self, file: str) -> tuple[ast.Module | None, str]:
        if file not in self._trees:
            text = text_of(self._archive, file, MOST)
            try:
                self._trees[file] = ast.parse(text), text
            except (SyntaxError, ValueError, RecursionError):
                self._trees[file] = None, text
        return self._trees[file]

    def has(self, name: str, depth: int = 0) -> bool | None:
        """Only the first name after the module is looked for: what a class offers can come
        from anywhere."""
        way = name.split(".")
        for cut in range(len(way), 0, -1):
            module = ".".join(way[:cut])
            if file := self._file(module):
                return True if cut == len(way) else self._in(file, module, way[cut], depth)
            if self._built(module):
                return None if cut < len(way) else True
            if module.replace(".", "/") in self._folders:  # shared by several packages
                return cut == len(way)
        return False

    def _in(self, file: str, module: str, name: str, depth: int) -> bool | None:
        tree, text = self._tree(file)
        if tree is None or depth > 6:
            return None
        unsure = any(word in text for word in _LAZY)
        package = module if "/__init__.py" in file else module.rpartition(".")[0]
        for node in ast.walk(tree):
            names = _given(node)
            if name in names:
                return True
            if "*" in names:
                there = self._star(node, package, name, depth)
                if there:
                    return True
                unsure = unsure or there is None
        return None if unsure else False

    def _star(self, node: ast.ImportFrom, package: str, name: str, depth: int) -> bool | None:
        """`from .x import *`: look in x. From another package: nobody knows."""
        if node.level:
            way = package.split(".")
            base = way[: len(way) - node.level + 1]
            module = ".".join([*base, *([node.module] if node.module else [])])
        else:
            module = node.module or ""
        file = self._file(module)
        return self._in(file, module, name, depth + 1) if file else None
