"""Maven Central: the list of versions, and each version's POM. A POM without a licence takes
its parent's, so parents are read too."""

from __future__ import annotations

import re
import xml.etree.ElementTree as ElementTree
from urllib.parse import quote

from deprecify.advisories.versions import early, key
from deprecify.known_apis import MAVEN
from deprecify.licences import proper
from deprecify.registry.model import About
from deprecify.registry.pypi import Get

HOST = "repo1.maven.org"
PARENTS = 6  # as far up as a licence is looked for


def _tree(body: bytes) -> ElementTree.Element:
    if b"<!ENTITY" in body or b"<!DOCTYPE" in body:
        raise ValueError("not a plain POM")
    return ElementTree.fromstring(re.sub(rb'\sxmlns="[^"]*"', b"", body, count=1))


def folder(name: str) -> str:
    group, _, artifact = name.partition(":")
    return f"/maven2/{quote(group.replace('.', '/'))}/{quote(artifact)}"


def about(get: Get, name: str, version: str) -> About | None:
    for _ in range(PARENTS):
        artifact = name.partition(":")[2]
        body = get(HOST, f"{folder(name)}/{quote(version)}/{quote(artifact)}-{quote(version)}.pom")
        if body is None:
            return None
        pom = _tree(body)
        said = [proper(one.findtext("name") or "") or proper(one.findtext("url") or "")
                for one in pom.iterfind("licenses/license")]  # fmt: skip
        if said:  # Maven's own rule: with several, you choose
            return About(" OR ".join(dict.fromkeys(filter(None, said))))
        above = pom.find("parent")
        if above is None:
            break
        name = f"{above.findtext('groupId', '').strip()}:{above.findtext('artifactId', '').strip()}"
        version = above.findtext("version", "").strip()
    return About()


def newest(get: Get, name: str) -> tuple[str, About] | None:
    body = get(HOST, f"{folder(name)}/maven-metadata.xml")
    if body is None:
        return None
    versions = [
        v.text.strip() for v in _tree(body).iterfind("versioning/versions/version") if v.text
    ]
    ready = [v for v in versions if not early(MAVEN, v) and key(MAVEN, v) is not None]
    if not ready:
        return None
    last = max(ready, key=lambda v: key(MAVEN, v))
    return last, about(get, name, last) or About()
