"""package-lock.json and npm-shrinkwrap.json, versions 1 to 3."""

from __future__ import annotations

import json

from deprecify.known_apis import NPM
from deprecify.packages.model import Lock, Package

PUBLIC = ("https://registry.npmjs.org/", "https://registry.yarnpkg.com/")
_SECTIONS = ("dependencies", "optionalDependencies", "peerDependencies")
MODULES = "node_modules/"


def _licence(info: dict) -> str:
    said = info.get("license", "")
    return said if isinstance(said, str) else str(said.get("type", ""))


def _found(at: str, name: str, everything: dict) -> str | None:
    """Where Node.js finds `name` from inside `at`: its own node_modules, then each one above."""
    while True:
        here = f"{at}/{MODULES}{name}" if at else MODULES + name
        if here in everything:
            return everything[here].get("resolved", "") if everything[here].get("link") else here
        if not at:
            return None
        at = at.rpartition("/" + MODULES)[0] if "/" + MODULES in at else ""


def _wants(info: dict, sections: tuple[str, ...]) -> list[str]:
    return [name for section in sections for name in info.get(section) or {}]


def _tree(everything: dict, file: str) -> Lock:
    lock = Lock()
    for at, info in everything.items():
        if info.get("link"):
            continue  # a member of the workspace, described under its own folder
        own = MODULES not in at
        wants = _wants(info, (*_SECTIONS, "devDependencies") if own else _SECTIONS)
        requires = [there for name in wants if (there := _found(at, name, everything))]
        name = info.get("name") or at.rpartition(MODULES)[2]
        if own:
            lock.own += [name] if name else []
            lock.roots += [there for there in requires if MODULES in there]
        elif info.get("version"):
            lock.packages.append(
                Package(NPM, name, info["version"], file, at, requires, licence=_licence(info),
                        dev=bool(info.get("dev") or info.get("devOptional")),
                        public=str(info.get("resolved", PUBLIC[0])).startswith(PUBLIC))
            )  # fmt: skip
    lock.roots = list(dict.fromkeys(lock.roots))
    return lock


def _flat(tables: dict, at: str = "") -> dict:
    """Version 1 nests packages in packages. Give them the paths that later versions use."""
    found = {}
    for name, info in tables.items():
        path = f"{at}/{MODULES}{name}" if at else MODULES + name
        found[path] = {
            **{k: v for k, v in info.items() if k in ("version", "resolved", "dev")},
            "dependencies": info.get("requires") if isinstance(info.get("requires"), dict) else {},
        }
        found |= _flat(info.get("dependencies") or {}, path)
    return found


def read(text: str, file: str) -> Lock:
    data = json.loads(text)
    if data.get("packages"):
        return _tree(data["packages"], file)
    everything = _flat(data.get("dependencies") or {})
    lock = _tree(everything, file)
    lock.own += [data["name"]] if data.get("name") else []
    return lock  # version 1 doesn't say what the project itself asks for: package.json does
