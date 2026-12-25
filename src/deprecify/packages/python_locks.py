"""uv.lock, poetry.lock and Pipfile.lock."""

from __future__ import annotations

import json
import tomllib

from deprecify.advisories.data import normal
from deprecify.known_apis import PYPI
from deprecify.packages.model import Lock, Package

_PYPI = ("https://pypi.org/", "https://pypi.python.org/", "https://files.pythonhosted.org/")
_LOCAL = ("editable", "virtual", "directory", "path")


def _names(items: list) -> list[tuple[str, str]]:
    return [(item["name"], item.get("version", "")) for item in items if "name" in item]


def uv(text: str, file: str) -> Lock:
    lock, raw = Lock(), tomllib.loads(text).get("package", [])
    versions: dict[str, list[str]] = {}
    for item in raw:
        versions.setdefault(item["name"], []).append(item.get("version", ""))

    def ids(items: list) -> list[str]:
        """uv names a version only when the lockfile holds more than one."""
        return [f"{name}@{version or versions.get(name, [''])[0]}"
                for name, version in _names(items) if name in versions]  # fmt: skip

    for item in raw:
        source, requires = item.get("source", {}), ids(item.get("dependencies", []))
        groups = item.get("dev-dependencies", {}).values()
        extras = item.get("optional-dependencies", {}).values()
        if any(kind in source for kind in _LOCAL):  # the project, or a member of its workspace
            lock.own.append(item["name"])
            lock.roots += [*requires, *(i for group in [*groups, *extras] for i in ids(group))]
            continue
        lock.packages.append(
            Package(PYPI, item["name"], item.get("version", ""), file,
                    id=f"{item['name']}@{item.get('version', '')}",
                    requires=[*requires, *(i for group in extras for i in ids(group))],
                    public=str(source.get("registry", "")).startswith(_PYPI))
        )  # fmt: skip
    lock.roots = list(dict.fromkeys(lock.roots))
    return lock


def poetry(text: str, file: str) -> Lock:
    lock = Lock()
    for item in tomllib.loads(text).get("package", []):
        source, groups = item.get("source", {}), item.get("groups", [item.get("category", "main")])
        if source.get("type") in ("directory", "file"):
            lock.own.append(item["name"])
            continue
        lock.packages.append(
            Package(PYPI, item["name"], item.get("version", ""), file,
                    id=normal(PYPI, item["name"]), dev="main" not in groups,
                    requires=[normal(PYPI, name) for name in item.get("dependencies", {})],
                    public=not source)
        )  # fmt: skip
    return lock


def pipfile(text: str, file: str) -> Lock:
    lock, data = Lock(), json.loads(text)
    for section in ("default", "develop"):
        for name, info in data.get(section, {}).items():
            if "path" in info or info.get("editable"):
                lock.own.append(name)
            elif not (section == "develop" and name in data.get("default", {})):
                version = info.get("version", "").removeprefix("==")
                lock.packages.append(
                    Package(PYPI, name, version, file, id=normal(PYPI, name),
                            dev=section == "develop", public="git" not in info)
                )  # fmt: skip
    return lock
