"""Whether any file names a package without importing it: a script, a settings file, a string
in the code, a style sheet. Such a package is in use. Documents don't count: a README that says
"pip install x" doesn't use x."""

from __future__ import annotations

import json
import os
import re
import tomllib
from pathlib import Path

from deprecify.scanner.files import excluded
from deprecify.scanner.manifests import is_manifest

MOST = 3_000_000  # bytes
# Not the project's own files. "build" and "dist" are looked into, as real code lives there too.
_SKIP = {
    ".git", ".hg", ".svn", "node_modules", ".venv", "venv", "site-packages", "__pycache__", ".tox",
    ".nox", ".yarn", ".next", ".nuxt", ".turbo", ".gradle", "bower_components",
}  # fmt: skip
_PASS = (".md", ".rst", ".txt", ".png", ".jpg", ".jpeg", ".gif", ".webp", ".ico", ".pdf", ".zip",
         ".gz", ".woff", ".woff2", ".ttf", ".mp4", ".mp3", ".wav", ".parquet", ".pyc", ".so",
         ".jar", ".csv", ".lock", ".svg", ".lockb")  # fmt: skip
_WORD = re.compile(rb"[A-Za-z0-9]+")
_NPM_LISTS = (
    "dependencies", "devDependencies", "peerDependencies", "optionalDependencies", "name", "pnpm",
    "peerDependenciesMeta", "resolutions", "overrides", "description", "keywords",
)  # fmt: skip
_UV_LISTS = ("sources", "dev-dependencies", "constraint-dependencies", "override-dependencies")
_POETRY_LISTS = ("dependencies", "dev-dependencies", "group", "extras")


def _package_json(data: dict) -> str:
    return json.dumps({key: value for key, value in data.items() if key not in _NPM_LISTS})


def _pyproject(data: dict) -> str:
    """The settings of other tools, without the lists of packages."""
    tools = data.get("tool", {})
    for name, lists in (("uv", _UV_LISTS), ("poetry", _POETRY_LISTS)):
        tools[name] = {k: v for k, v in tools.get(name, {}).items() if k not in lists}
    project = data.get("project", {})
    rest = {k: v for k, v in project.items() if "scripts" in k or k == "entry-points"}
    return json.dumps([tools, rest, data.get("build-system", {}).get("build-backend")], default=str)


def _text(path: Path) -> bytes:
    """A file's own words. For a manifest: without its lists of packages."""
    if path.name == "package.json":
        return _package_json(json.loads(path.read_bytes())).encode()
    if path.name == "pyproject.toml":
        return _pyproject(tomllib.loads(path.read_text(encoding="utf-8-sig"))).encode()
    if is_manifest(path) or path.name in ("setup.py", "Pipfile"):
        return b""
    return path.read_bytes() if path.stat().st_size <= MOST else b""


def files(root: Path, exclude: tuple[str, ...] = ()):
    locks = ("package-lock.json", "pnpm-lock.yaml")
    for folder, folders, names in os.walk(root):
        here = Path(folder).relative_to(root).as_posix()
        prefix = "" if here == "." else here + "/"
        folders[:] = [
            name for name in folders
            if name not in _SKIP and not excluded(prefix + name, name, exclude)
        ]  # fmt: skip
        for name in names:
            path = Path(folder) / name
            if name in locks or name.lower().endswith(_PASS) or path.is_symlink():
                continue
            if not excluded(prefix + name, name, exclude):
                yield path


def _way(word: str) -> tuple[set[bytes], re.Pattern]:
    """The pieces a file must have before it's worth looking for the whole word."""
    raw = word.encode()
    whole = re.compile(rb"(?<![\w-])" + re.escape(raw) + rb"(?![\w-])", re.I)
    return {piece.lower() for piece in _WORD.findall(raw)}, whole


def mentioned(root: Path, wanted: dict, exclude: tuple[str, ...] = ()) -> set:
    """`wanted`: {key: the words that would name it}. Gives the keys that some file names."""
    left = {key: [_way(w) for w in words if _way(w)[0]] for key, words in wanted.items()}
    found = set()
    for path in files(root, exclude):
        if not left:
            break
        try:
            body = _text(path)
        except (OSError, ValueError, AttributeError, TypeError):
            continue
        said = {word.lower() for word in _WORD.findall(body)}
        now = {key for key, ways in left.items()
               if any(pieces <= said and way.search(body) for pieces, way in ways)}  # fmt: skip
        found |= now
        for key in now:
            del left[key]
    return found
