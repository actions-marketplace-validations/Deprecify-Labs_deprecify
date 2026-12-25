"""The languages, their dates, and how a version is written: "3.9.18-slim" is Python 3.9."""

from __future__ import annotations

import re
import tomllib
from dataclasses import dataclass
from datetime import date
from functools import cache
from importlib import resources


@dataclass(frozen=True)
class Runtime:
    id: str
    title: str
    source: str
    newest: str  # the one to move to
    ends: dict[str, date]


@cache
def runtimes() -> dict[str, Runtime]:
    text = (resources.files("deprecify.runtimes") / "data.toml").read_text(encoding="utf-8")
    return {name: Runtime(name, **table) for name, table in tomllib.loads(text).items()}


def short(language: str, text: str) -> str:
    """The part of a version that has a date, or "" when `text` allows more than one: ">=3.9"
    says what a project accepts, not what it runs on."""
    text = text.strip().strip("\"'").lower().removeprefix("python-").removeprefix("v")
    text = re.sub(r"^(temurin|zulu|corretto|openjdk|adopt\w*|liberica|graalvm)[-@]", "", text)
    found = re.fullmatch(r"(\d+)(?:\.(\d+|x|\*))?(?:\.(\d+|x|\*))?([-+._][\w.+-]*)?", text)
    if found is None:
        return ""
    major, minor = found[1], found[2]
    if language == "python":
        return f"{major}.{minor}" if minor and minor.isdigit() else ""
    if language == "java" and major == "1" and minor:
        return minor  # 1.8 is Java 8
    return major
