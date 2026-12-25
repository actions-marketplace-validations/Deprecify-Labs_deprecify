"""Which toolchain runs a project's tests: the one most of the changed files are written for
(Python on a tie), among those the project has tests for."""

from __future__ import annotations

from pathlib import Path

from deprecify.verify import java_tools, node_tools, project
from deprecify.verify.python_tools import PythonTools

NONE = (
    "the project has no tests Deprecify runs "
    "(pytest, Jest, Vitest, Mocha, node --test, Maven or Gradle)"
)


ANY = (".txt", ".in")  # also the names of files that aren't Python's


def reaches(tools, file: str) -> bool:
    """False for code and package files of another language: these tests say nothing on them."""

    def belongs(to) -> bool:
        return file.endswith((*to.files, *(name for name in to.manifests if name not in ANY)))

    every = (PythonTools, node_tools.NodeTools, java_tools.JavaTools)
    return belongs(tools) or not any(map(belongs, every))


def choose(root: Path, changed: list[str], cache: Path, kind: str | None = None):
    python = project.plan(root)
    found = [
        PythonTools(python) if python else None,
        node_tools.plan(root),
        java_tools.plan(root, cache),
    ]
    options = [t for t in found if t is not None and kind in (None, t.kind)]
    if not options:
        return None

    def fits(tools) -> tuple[int, int]:  # with no code changed, whose manifests changed
        return (
            sum(file.endswith(tools.files) for file in changed),
            sum(file.endswith(tools.manifests) for file in changed),
        )

    return max(options, key=fits)
