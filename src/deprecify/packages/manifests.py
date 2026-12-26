"""What manifests ask for, the exact versions they pin, and the names of the project itself."""

from __future__ import annotations

import json
import re
import tomllib
import xml.etree.ElementTree as ElementTree
from pathlib import Path

from deprecify.advisories.versions import key
from deprecify.known_apis import MAVEN, NPM, PYPI
from deprecify.models import Dependency
from deprecify.scanner.manifests.maven import _child_text

# Not from a registry: a folder, a workspace, git, or a web address
_ELSEWHERE = re.compile(
    r"^(@\s|file:|link:|portal:|workspace:|git|github:|http|npm:)|^[\w.-]+/[\w.-]+"
)
# Only one way to read each character, so a long version in a bad file can't slow the scan down
_EXACT = re.compile(r"^v?\d[0-9A-Za-z]*(?:[-.+][0-9A-Za-z]+)*$")


def exact(dep: Dependency) -> str:
    """The one version it allows, or "" when more than one would do."""
    text = dep.specifier.strip()
    if dep.ecosystem == PYPI:
        if not text.startswith("==") or "," in text or "*" in text:
            return ""
        text = text.lstrip("=").strip()
    elif dep.ecosystem == NPM:
        text = text.lstrip("=")
        if text.count(".") < 2:
            return ""  # "4" and "4.1" are ranges
    return text if _EXACT.match(text) and key(dep.ecosystem, text) is not None else ""


def elsewhere(dep: Dependency) -> bool:
    return bool(_ELSEWHERE.match(dep.specifier.strip()))


def _pom(text: str) -> str:
    project = ElementTree.fromstring(text)
    parent = next((c for c in project if c.tag.endswith("parent")), None)
    group = _child_text(project, "groupId") or (
        _child_text(parent, "groupId") if parent is not None else ""
    )
    return f"{group}:{_child_text(project, 'artifactId')}"


def own_name(path: Path) -> tuple[str, str] | None:
    """(registry, name) of the package this manifest describes: the project's own code."""
    try:
        text = path.read_text(encoding="utf-8-sig")
        if path.name == "package.json":
            name = json.loads(text).get("name")
            return (NPM, name) if isinstance(name, str) else None
        if path.name == "pyproject.toml":
            data = tomllib.loads(text)
            name = data.get("project", {}).get("name") or (
                data.get("tool", {}).get("poetry", {}).get("name")
            )
            return (PYPI, name) if isinstance(name, str) else None
        if path.name == "pom.xml" and "<!ENTITY" not in text:
            return MAVEN, _pom(text)
    except (OSError, ValueError, AttributeError, ElementTree.ParseError):
        pass  # the scan already says that it couldn't read this file
    return None
