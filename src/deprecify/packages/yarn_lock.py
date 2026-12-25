"""yarn.lock, of Yarn 1 (its own format) and of Yarn 2 and later (YAML)."""

from __future__ import annotations

import re

import yaml

from deprecify.known_apis import NPM
from deprecify.packages.model import Lock, Package
from deprecify.packages.npm_lock import PUBLIC

_ENTRY = re.compile(r'^\s+(?:"([^"]+)"|([^\s"]+)) "?([^"]*)"?$')


def split(descriptor: str) -> tuple[str, str]:
    """("@scope/name", "npm:^1.0.0") from `@scope/name@npm:^1.0.0`."""
    at = descriptor.find("@", 1)
    return (descriptor[:at], descriptor[at + 1 :]) if at > 0 else (descriptor, "")


def _real(descriptor: str) -> str:
    """The package's own name: `short@npm:long-name@1.0` is another name for long-name."""
    name, wanted = split(descriptor)
    alias = wanted.removeprefix("npm:")
    return split(alias)[0] if wanted != alias and "@" in alias[1:] else name


def _classic(text: str, file: str) -> Lock:
    lock, block, asks = Lock(), {}, {}
    wanted: list[tuple[Package, list[str]]] = []

    def close() -> None:
        if block.get("version"):
            names = block["names"]
            package = Package(NPM, _real(names[0]), block["version"], file, names[0])
            package.public = block.get("resolved", PUBLIC[0]).startswith(PUBLIC)
            lock.packages.append(package)
            asks.update(dict.fromkeys(names, names[0]))
            wanted.append((package, block["needs"]))
        block.clear()

    for line in text.splitlines():
        if not line.strip() or line.startswith("#"):
            continue
        if not line[0].isspace():
            close()
            names = [part.strip().strip('"') for part in line.rstrip(":").split(",")]
            block.update(names=names, needs=[], inside=False)
        elif line.startswith("    "):
            found = _ENTRY.match(line)
            if found and block.get("inside"):
                block["needs"].append(f"{found[1] or found[2]}@{found[3]}")
        else:
            key, _, value = line.strip().partition(" ")
            block["inside"] = key in ("dependencies:", "optionalDependencies:")
            block[key] = value.strip('"')
    close()
    for package, needs in wanted:
        package.requires = [asks[need] for need in needs if need in asks]
    return lock


def _berry(text: str, file: str) -> Lock:
    lock, asks = Lock(), {}
    entries = {k: v for k, v in yaml.load(text, Loader=getattr(yaml, "CSafeLoader", yaml.SafeLoader)
               ).items() if isinstance(v, dict) and "resolution" in v}  # fmt: skip
    for names, info in entries.items():
        for name in names.split(", "):
            asks[name] = info["resolution"]
    for info in entries.values():
        needs = {**(info.get("dependencies") or {}), **(info.get("optionalDependencies") or {})}
        requires = [asks[d] for k, v in needs.items() if (d := f"{k}@{v}") in asks]
        name, kind = split(info["resolution"])
        if "workspace:" in kind or info.get("linkType") == "soft":
            lock.own.append(name)
            lock.roots += requires
        else:
            lock.packages.append(Package(NPM, name, str(info["version"]), file, info["resolution"],
                                         requires, public=kind.startswith("npm:")))  # fmt: skip
    kept = {package.id for package in lock.packages}
    lock.roots = [root for root in dict.fromkeys(lock.roots) if root in kept]
    return lock


def read(text: str, file: str) -> Lock:
    return _berry(text, file) if re.search(r"^__metadata:", text, re.M) else _classic(text, file)
