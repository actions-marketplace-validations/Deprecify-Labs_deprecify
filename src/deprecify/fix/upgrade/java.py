"""pom.xml, Gradle scripts and version catalogs: change a version where it is written."""

from __future__ import annotations

import re

_DEPENDENCY = re.compile(r"<dependency>.*?</dependency>", re.S)
_VERSION = re.compile(r"(<version>\s*)([^<\s]+)(\s*</version>)")
_PROPERTY = re.compile(r"\$\{([^}]+)\}")


def _pom(text: str, group: str, artifact: str, to: str) -> str:
    properties = []

    def change(found: re.Match) -> str:
        block = found[0]
        if not re.search(rf"<groupId>\s*{re.escape(group)}\s*</groupId>", block):
            return block
        if not re.search(rf"<artifactId>\s*{re.escape(artifact)}\s*</artifactId>", block):
            return block
        version = _VERSION.search(block)
        if version and (named := _PROPERTY.fullmatch(version[2])):
            properties.append(named[1])
            return block
        return _VERSION.sub(lambda v: v[1] + to + v[3], block, count=1)

    text = _DEPENDENCY.sub(change, text)
    for name in properties:  # the version is written once, in <properties>
        tag = re.escape(name)
        text = re.sub(rf"(<{tag}>\s*)[^<\s]+(\s*</{tag}>)", rf"\g<1>{to}\g<2>", text)
    return text


def _gradle(text: str, group: str, artifact: str, to: str) -> str:
    both = rf"{re.escape(group)}:{re.escape(artifact)}"
    text = re.sub(rf"""(["']{both}:)[\w.+-]+(?=[@"'])""", rf"\g<1>{to}", text)
    a, b = re.escape(group), re.escape(artifact)
    named = rf"""(group\s*[:=]\s*["']{a}["']\s*,\s*name\s*[:=]\s*["']{b}["']\s*,\s*"""
    return re.sub(named + r"""version\s*[:=]\s*["'])[\w.+-]+""", rf"\g<1>{to}", text)


def _catalog(text: str, group: str, artifact: str, to: str) -> str:
    """libs.versions.toml: the version is in the library's line, or in [versions] by a name."""
    text = _gradle(text, group, artifact, to)
    for line in text.splitlines():
        ours = re.search(
            rf"""module\s*=\s*["']{re.escape(group)}:{re.escape(artifact)}["']""", line
        )
        ours = ours or (
            re.search(rf"""group\s*=\s*["']{re.escape(group)}["']""", line)
            and re.search(rf"""name\s*=\s*["']{re.escape(artifact)}["']""", line)
        )
        if not ours:
            continue
        if named := re.search(r"""version\.ref\s*=\s*["']([\w.-]+)["']""", line):
            entry = rf"""(?m)^(\s*{re.escape(named[1])}\s*=\s*["'])[^"']+"""
            text = re.sub(entry, rf"\g<1>{to}", text, count=1)
        else:
            new = re.sub(r"""(version\s*=\s*["'])[^"']+""", rf"\g<1>{to}", line)
            text = text.replace(line, new, 1)
    return text


def edit(text: str, name: str, package: str, to: str) -> str:
    """`name` is the manifest's file name."""
    group, _, artifact = package.partition(":")
    if name == "pom.xml":
        return _pom(text, group, artifact, to)
    if name.endswith(".versions.toml"):
        return _catalog(text, group, artifact, to)
    return _gradle(text, group, artifact, to) if ".gradle" in name else text
