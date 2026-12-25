"""build.gradle(.kts), version catalogs and Gradle lockfiles, read as text."""

from __future__ import annotations

import re
import tomllib
from pathlib import Path

from deprecify.known_apis import MAVEN
from deprecify.models import Dependency

# "group:artifact:version" strings, and the map form group: '...', name: '...', version: '...'
_GRADLE_STRING = re.compile(r"""["']([\w.\-]+):([\w.\-]+)(?::([^:@"'\s]+))?(?:@\w+)?["']""")
_GRADLE_MAP = re.compile(
    r"""group\s*[:=]\s*["']([^"']+)["']\s*,\s*name\s*[:=]\s*["']([^"']+)["']"""
    r"""(?:\s*,\s*version\s*[:=]\s*["']([^"']+)["'])?"""
)


def read_gradle(path: Path, root: Path) -> list[Dependency]:
    """build.gradle and build.gradle.kts, read as text: the build script is never run."""
    source = path.relative_to(root).as_posix()
    deps = []
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        code = line.split("//", 1)[0]
        for pattern in (_GRADLE_STRING, _GRADLE_MAP):
            for group, artifact, version in pattern.findall(code):
                deps.append(Dependency(f"{group}:{artifact}", version, source, ecosystem=MAVEN))
    return deps


def read_version_catalog(path: Path, root: Path) -> list[Dependency]:
    """gradle/libs.versions.toml: the [libraries] table, with version.ref resolved."""
    data = tomllib.loads(path.read_text(encoding="utf-8-sig"))
    source = path.relative_to(root).as_posix()
    deps = []
    for library in data.get("libraries", {}).values():
        module, spec = _library(library)
        if module:
            version = _version(spec, data.get("versions", {}))
            deps.append(Dependency(module, version, source, ecosystem=MAVEN))
    return deps


def _library(library: object) -> tuple[str, object]:
    """The module and the version of "group:name:1.2", or of a table that spells them out."""
    if isinstance(library, str):
        group, *rest = library.split(":")
        return (f"{group}:{rest[0]}", rest[1] if len(rest) > 1 else "") if rest else ("", "")
    if not isinstance(library, dict):
        return "", ""
    apart = f"{library['group']}:{library['name']}" if {"group", "name"} <= library.keys() else ""
    return library.get("module") or apart, library.get("version", "")


def _version(spec: object, versions: dict) -> str:
    """The version that a text, { ref = "aws" } or { strictly = "1.2" } stands for."""
    if isinstance(spec, str):
        return spec
    if not isinstance(spec, dict):
        return ""
    if "ref" in spec:
        return _version(versions.get(spec["ref"], ""), versions)
    return next((str(spec[k]) for k in ("strictly", "require", "prefer") if k in spec), "")


def read_gradle_lockfile(path: Path, root: Path) -> list[Dependency]:
    """gradle.lockfile: `group:artifact:version=configurations` lines."""
    source = path.relative_to(root).as_posix()
    deps = []
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        line = line.strip()
        if not line or line.startswith(("#", "empty=")):
            continue
        parts = line.split("=", 1)[0].split(":")
        if len(parts) == 3:
            group, artifact, version = parts
            deps.append(
                Dependency(
                    f"{group}:{artifact}", f"=={version}", source, locked=True, ecosystem=MAVEN
                )
            )
    return deps
