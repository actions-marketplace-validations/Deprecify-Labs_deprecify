"""The classes a repository's own Java files declare: never mistaken for an SDK."""

from __future__ import annotations

from pathlib import Path

from deprecify.scanner.java.syntax import declared_package, declared_types, java_files


def project_classes(sources: list[Path]) -> tuple[frozenset[str], frozenset[str]]:
    """Full names and simple names of every class the repository's Java files declare."""
    classes, types = set(), set()
    for _, text in java_files(sources):
        package = declared_package(text[:4000])
        for name in declared_types(text):
            types.add(name)
            classes.add(f"{package}.{name}" if package else name)
    return frozenset(classes), frozenset(types)
