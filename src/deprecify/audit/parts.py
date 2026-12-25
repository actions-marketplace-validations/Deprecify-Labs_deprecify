"""Which part of a project a file belongs to: its own code, its tests, its examples or its
docs. A problem in a test is worth knowing, but it can't stop the app."""

from __future__ import annotations

import re

_TESTS = re.compile(
    r"(^|/)([\w-]*[_-])?(tests?|__tests__|spec|specs|testing|e2e)(/|$)"  # a test folder
    r"|(^|/|[-_.])(tests?|spec)([-_.][^/]*)?$"  # or a test file: test_x.py, x_test.go, x.test.ts
    r"|(^|/)conftest\.py$"
)
_JAVA_TEST = re.compile(r"[a-z0-9]Tests?\.(java|kt)$")  # Java's convention: ChatModelTest.java
_EXAMPLES = re.compile(
    r"(^|/)(examples?|samples?|sample_apps|demos?|cookbooks?|notebooks?"
    r"|quickstarts?|tutorials?|templates?)(/|$)",
    re.I,
)
_DOCS = re.compile(r"(^|/)(docs?|documentation|website|site)(/|$)", re.I)


def part(path: str) -> str:
    """ "tests", "examples", "docs", or "code" for the project's own code."""
    if _TESTS.search(path.lower()) or _JAVA_TEST.search(path):
        return "tests"
    if _EXAMPLES.search(path):
        return "examples"
    if _DOCS.search(path):
        return "docs"
    return "code"
