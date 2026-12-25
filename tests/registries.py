"""Stand-in registries for the tests: a few made-up packages, answered as PyPI, npm and Maven
Central answer. Nothing here uses the internet.

    pages(
        pypi={"web-kit": {"2.0": {"licence": "MIT", "needs": ["parser>=1"], "files": {...}}}},
        npm={"left": {"1.0.0": {"licence": "MIT", "files": {"index.js": "..."}, "bin": {...}}}},
        maven={"org.x:y": {"1.0": {"licence": "Apache-2.0", "classes": ["org/x/Y"]}}},
    )

The last version of a package is its newest. "files" makes a wheel or a tarball."""

import io
import json
import tarfile
import zipfile
from email.message import Message
from types import SimpleNamespace
from urllib.parse import quote

HOSTED = "files.pythonhosted.org"


def _zip(files):
    held = io.BytesIO()
    with zipfile.ZipFile(held, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, text in files.items():
            archive.writestr(name, text)
    return held.getvalue()


def _tarball(files):
    held = io.BytesIO()
    with tarfile.open(fileobj=held, mode="w:gz") as archive:
        for name, text in files.items():
            member = tarfile.TarInfo(f"package/{name}")
            member.size = len(text.encode())
            archive.addfile(member, io.BytesIO(text.encode()))
    return held.getvalue()


def _pypi(name, version, about):
    info = {"version": version, "license_expression": about.get("licence", ""),
            "license": about.get("field", ""), "classifiers": about.get("classifiers", []),
            "requires_dist": about.get("needs", [])}  # fmt: skip
    urls, files = [], {}
    if "files" in about:
        path, body = f"/packages/{name}-{version}.whl", _zip(about["files"])
        urls = [{"packagetype": "bdist_wheel", "size": len(body), "url": f"https://{HOSTED}{path}"}]
        files[HOSTED, path] = body
    return json.dumps({"info": info, "urls": urls}).encode(), files


def _npm(name, version, about):
    page = {"name": name, "version": version, "dependencies": about.get("needs", {}),
            "peerDependencies": about.get("peers", {}), "bin": about.get("bin", {})}  # fmt: skip
    page |= {"license": about["licence"]} if "licence" in about else {}
    files = {}
    if "files" in about:
        path = f"/{name}/-/{version}.tgz"
        page["dist"] = {"tarball": f"https://registry.npmjs.org{path}"}
        files["registry.npmjs.org", path] = _tarball(about["files"])
    return json.dumps(page).encode(), files


def _maven(name, version, about):
    said = f"<license><name>{about['licence']}</name></license>" if "licence" in about else ""
    parent = ""
    if "parent" in about:
        group, artifact, above = about["parent"].split(":")
        parent = (f"<parent><groupId>{group}</groupId><artifactId>{artifact}</artifactId>"
                  f"<version>{above}</version></parent>")  # fmt: skip
    pom = f'<project xmlns="x">{parent}<licenses>{said}</licenses></project>'.encode()
    return pom, _zip({f"{one}.class": "" for one in about.get("classes", [])})


def pages(pypi=None, npm=None, maven=None):
    """(host, path) -> body."""
    found = {}
    for name, versions in (pypi or {}).items():
        for version, about in versions.items():
            body, files = _pypi(name, version, about)
            found |= {("pypi.org", f"/pypi/{name}/{version}/json"): body, **files}
        found["pypi.org", f"/pypi/{name}/json"] = body
    for name, versions in (npm or {}).items():
        for version, about in versions.items():
            body, files = _npm(name, version, about)
            at = f"/{quote(name, safe='@')}/"
            found |= {("registry.npmjs.org", at + version): body, **files}
        found["registry.npmjs.org", at + "latest"] = body
    for name, versions in (maven or {}).items():
        group, artifact = name.split(":")
        at = f"/maven2/{group.replace('.', '/')}/{artifact}"
        for version, about in versions.items():
            pom, jar = _maven(name, version, about)
            found["repo1.maven.org", f"{at}/{version}/{artifact}-{version}.pom"] = pom
            found["repo1.maven.org", f"{at}/{version}/{artifact}-{version}.jar"] = jar
        listed = "".join(f"<version>{version}</version>" for version in versions)
        listed = f"<metadata><versioning><versions>{listed}</versions></versioning></metadata>"
        found["repo1.maven.org", f"{at}/maven-metadata.xml"] = listed.encode()
    return found


def answer(body, span=None):
    """What web._ask gives: the status, the answer with its headers, and the body."""
    said = SimpleNamespace(headers=Message())
    if body is None:
        return 404, said, b""
    if span:
        first, last = span.removeprefix("bytes=").split("-")
        return 206, said, body[int(first) : int(last) + 1]
    return 200, said, body
