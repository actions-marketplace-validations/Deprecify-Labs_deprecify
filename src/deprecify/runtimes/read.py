"""The version that one file names, for each kind of file that can name one."""

from __future__ import annotations

import json
import re
from itertools import islice

from deprecify.runtimes.versions import short
from deprecify.runtimes.workflows import Wanted, is_workflow, line_of, workflow

PYTHON, NODE, JAVA = "python", "node", "java"
_FILES = {".python-version": PYTHON, "runtime.txt": PYTHON, ".nvmrc": NODE,
          ".node-version": NODE, ".java-version": JAVA}  # fmt: skip
_TOOLS = {"python": PYTHON, "nodejs": NODE, "node": NODE, "java": JAVA}  # .tool-versions
_IMAGE = re.compile(
    r"^\s*FROM\s+(?:--\S+\s+)*(?:[\w.-]+(?::\d+)?/)*([\w.-]+):([\w.+-]+)", re.I | re.M
)
_IMAGES = {"python": PYTHON, "node": NODE, "eclipse-temurin": JAVA, "openjdk": JAVA,
           "amazoncorretto": JAVA, "ibm-semeru-runtimes": JAVA, "azul-zulu": JAVA}  # fmt: skip
_POM = re.compile(
    r"<(?:maven\.compiler\.release|maven\.compiler\.source|java\.version|release)>\s*([\d.]+)\s*</"
)
_GRADLE = re.compile(
    r"(?:JavaLanguageVersion\.of\(|JavaVersion\.VERSION_|(?:source|target)Compatibility\s*=\s*"
    r"['\"]?)([\d._]+)"
)
_PIPFILE = re.compile(r'python_version\s*=\s*"([\d.]+)"')


def _docker(name: str) -> bool:
    name = name.lower()
    return name.startswith(("dockerfile", "containerfile")) or name.endswith(".dockerfile")


def _tools(text: str) -> Wanted:
    """.tool-versions: a tool and its version on each line."""
    for number, line in enumerate(text.splitlines(), 1):
        tool, _, version = line.strip().partition(" ")
        if tool in _TOOLS:
            yield _TOOLS[tool], short(_TOOLS[tool], version), number


def _images(text: str) -> Wanted:
    for found in _IMAGE.finditer(text):
        if language := _IMAGES.get(found[1].lower()):
            yield language, short(language, found[2]), line_of(text, found, 1)


def _engines(text: str) -> Wanted:
    """package.json's "engines", when it names one version and not a range."""
    wants = (json.loads(text).get("engines") or {}).get("node", "")
    exact = wants.strip().removesuffix(".x") if isinstance(wants, str) else ""
    yield NODE, short(NODE, exact), text.count("\n", 0, text.find('"node"')) + 1


def _named(text: str, language: str, pattern: re.Pattern) -> Wanted:
    for found in pattern.finditer(text):
        yield language, short(language, found[1].replace("_", ".")), line_of(text, found, 1)


def read(name: str, file: str, text: str) -> Wanted:
    if name in _FILES:
        said = next((line for line in text.splitlines() if line.strip()[:1] not in ("", "#")), "")
        return iter([(_FILES[name], short(_FILES[name], said), 1)])
    if is_workflow(file):
        return workflow(text)
    if _docker(name):
        return _images(text)
    if name.startswith("build.gradle"):
        return _named(text, JAVA, _GRADLE)
    if name == "Pipfile":
        return islice(_named(text, PYTHON, _PIPFILE), 1)
    if name == "pom.xml":
        return _named(text, JAVA, _POM)
    return {".tool-versions": _tools, "package.json": _engines}[name](text)


def wanted(name: str, file: str) -> bool:
    known = (*_FILES, ".tool-versions", "pom.xml", "package.json", "Pipfile")
    if name in known or name.startswith("build.gradle") or _docker(name):
        return True
    return is_workflow(file) and name.endswith((".yml", ".yaml"))
