"""pom.xml, with ${properties} resolved. Files that declare entities are refused."""

from __future__ import annotations

import re
import xml.etree.ElementTree as ElementTree
from pathlib import Path

from deprecify.known_apis import MAVEN
from deprecify.models import Dependency

_PROPERTY = re.compile(r"\$\{([^}]+)\}")


def _local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def _child_text(element: ElementTree.Element, name: str) -> str:
    for child in element:
        if _local(child.tag) == name:
            return (child.text or "").strip()
    return ""


def _properties(project: ElementTree.Element) -> dict[str, str]:
    version = _child_text(project, "version")
    found = {"project.version": version, "version": version}
    for element in project.iter():
        if _local(element.tag) == "properties":
            found |= {_local(prop.tag): (prop.text or "").strip() for prop in element}
    return found


def _expand(value: str, properties: dict[str, str]) -> str:
    for _ in range(5):  # properties may refer to other properties
        expanded = _PROPERTY.sub(lambda m: properties.get(m.group(1), m.group(0)), value)
        if expanded == value:
            break
        value = expanded
    return value


def read_pom(path: Path, root: Path) -> list[Dependency]:
    """pom.xml: <dependencies>, <dependencyManagement> and profiles. ${properties} resolved."""
    text = path.read_text(encoding="utf-8-sig")
    if "<!ENTITY" in text:
        raise ValueError("entity declarations are not allowed in pom.xml")
    project = ElementTree.fromstring(text)
    source, properties = path.relative_to(root).as_posix(), _properties(project)
    deps = []
    for element in (e for e in project.iter() if _local(e.tag) == "dependency"):
        parts = [_child_text(element, part) for part in ("groupId", "artifactId", "version")]
        if parts[0] and parts[1]:
            group, artifact, version = (_expand(part, properties) for part in parts)
            deps.append(Dependency(f"{group}:{artifact}", version, source, ecosystem=MAVEN))
    return deps
