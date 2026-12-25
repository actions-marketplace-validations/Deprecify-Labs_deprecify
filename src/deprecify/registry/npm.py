"""npm's page for one version of a package. "latest" is a version too."""

from __future__ import annotations

import json
from urllib.parse import quote, urlsplit

from deprecify.licences import proper
from deprecify.registry.model import About
from deprecify.registry.pypi import Get

HOST = "registry.npmjs.org"


def licence(info: dict) -> str:
    """ "MIT", or the older {"type": "MIT"}, or a list of those to choose from."""
    said = info.get("license") or info.get("licenses") or ""
    several = said if isinstance(said, list) else [said]
    names = [one.get("type", "") if isinstance(one, dict) else one for one in several]
    return " OR ".join(filter(None, (proper(name) for name in names if isinstance(name, str))))


def read(info: dict) -> About:
    peers = info.get("peerDependencies") or {}
    needs = [*(info.get("dependencies") or {}), *(info.get("optionalDependencies") or {})]
    return About(licence(info), tuple(dict.fromkeys(needs)), tuple(peers))


def page(get: Get, name: str, version: str) -> dict | None:
    body = get(HOST, f"/{quote(name, safe='@')}/{quote(version, safe='')}")
    return None if body is None else json.loads(body)


def about(get: Get, name: str, version: str) -> About | None:
    info = page(get, name, version)
    return None if info is None else read(info)


def newest(get: Get, name: str) -> tuple[str, About] | None:
    info = page(get, name, "latest")
    return None if info is None else (info["version"], read(info))


def tarball(get: Get, name: str, version: str) -> bytes | None:
    """The package itself, held in memory."""
    info = page(get, name, version) or {}
    url = urlsplit(info.get("dist", {}).get("tarball", ""))
    return get(url.netloc, url.path) if url.netloc else None
