"""pnpm-lock.yaml, lockfile versions 5 to 9."""

from __future__ import annotations

import re

import yaml

from deprecify.known_apis import NPM
from deprecify.packages.model import Lock, Package

_LOADER = getattr(yaml, "CSafeLoader", yaml.SafeLoader)  # the fast one, when it's there
# openai@4.20.1(zod@3.22.4), /openai@4.20.1, /openai/4.20.1_zod@3.22.4, @scope/pkg@1.0.0
_KEY = re.compile(r"^/?((?:@[^/@]+/)?[^/@()]+)[@/](\d[^()_\s]*)")
_SECTIONS = ("dependencies", "optionalDependencies", "devDependencies")


def _name_and_version(key: str) -> tuple[str, str] | None:
    found = _KEY.match(key)
    return (found[1], found[2]) if found else None


def _target(name: str, spec: object) -> tuple[str, str] | None:
    """What a dependency was resolved to: "1.2.3(peer@4)", or "other-name@1.2.3" for an alias."""
    version = str(spec.get("version", "")) if isinstance(spec, dict) else str(spec)
    if version.startswith(("link:", "file:", "http", "git")):
        return None
    if version[:1].isdigit():
        return name, re.split(r"[(_]", version)[0]
    return _name_and_version(version)


def _needs(tables: dict, sections: tuple[str, ...]) -> list[str]:
    found = [_target(name, spec) for section in sections
             for name, spec in (tables.get(section) or {}).items()]  # fmt: skip
    return [f"{name}@{version}" for name, version in filter(None, found)]


def _document(data: dict, file: str, lock: Lock) -> None:
    packages: dict[str, Package] = {}
    for key, info in (data.get("packages") or {}).items():
        parsed, info = _name_and_version(key), info or {}
        if parsed is None:
            continue  # from git or a web address, without a version
        name, version = parsed
        package = packages.setdefault(f"{name}@{version}", Package(
            NPM, name, version, file, f"{name}@{version}", dev=bool(info.get("dev")),
            public="tarball" not in (info.get("resolution") or {})))  # fmt: skip
        package.requires += _needs(info, _SECTIONS[:2])
    for key, info in (data.get("snapshots") or {}).items():  # version 9 keeps the tree here
        parsed = _name_and_version(key)
        if parsed and "@".join(parsed) in packages:
            packages["@".join(parsed)].requires += _needs(info or {}, _SECTIONS[:2])
    for package in packages.values():
        package.requires = [r for r in dict.fromkeys(package.requires) if r in packages]
    importers = list((data.get("importers") or {".": data}).values())
    lock.packages += packages.values()
    lock.roots += [need for tables in importers for need in _needs(tables or {}, _SECTIONS)
                   if need in packages]  # fmt: skip
    if importers and "snapshots" in data:  # version 9 doesn't say what is only for development
        _mark_dev(packages, [n for t in importers for n in _needs(t or {}, _SECTIONS[:2])])


def _mark_dev(packages: dict[str, Package], start: list[str]) -> None:
    seen, todo = set(), [name for name in start if name in packages]
    while todo:
        name = todo.pop()
        if name not in seen:
            seen.add(name)
            todo += packages[name].requires
    for name, package in packages.items():
        package.dev = name not in seen


def read(text: str, file: str) -> Lock:
    lock = Lock()
    for data in yaml.load_all(text, Loader=_LOADER):  # newer versions keep two documents
        if isinstance(data, dict):
            _document(data, file, lock)
    lock.roots = list(dict.fromkeys(lock.roots))
    return lock
