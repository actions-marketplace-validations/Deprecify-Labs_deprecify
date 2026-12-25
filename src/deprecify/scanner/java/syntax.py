"""Helpers that read tree-sitter nodes or source text without any scope."""

from __future__ import annotations

import re
from collections.abc import Iterable, Iterator
from pathlib import Path

from tree_sitter import Node

from deprecify.scanner.tree import joined as joined  # shared by both scanners
from deprecify.scanner.tree import node_text as node_text


def named(node: Node | None) -> list[Node]:
    if node is None:
        return []
    return [c for c in node.named_children if c.type not in ("line_comment", "block_comment")]


def inside(node: Node) -> Node | None:
    """The expression in brackets, or the plain type of a generic one: the first part."""
    return next(iter(named(node)), None)


def dotted_name(node: Node) -> str | None:
    """`com.stripe.Stripe` written as identifiers and field accesses -> its text."""
    if node.type == "identifier":
        return node_text(node)
    if node.type in ("field_access", "scoped_identifier"):
        obj = node.child_by_field_name("object") or node.child_by_field_name("scope")
        name = node.child_by_field_name("field") or node.child_by_field_name("name")
        head = dotted_name(obj) if obj is not None else None
        return f"{head}.{node_text(name)}" if head and name is not None else None
    return None


_PACKAGE = re.compile(r"^\s*package\s+([\w.]+)\s*;", re.MULTILINE)
_DECLARED_TYPE = re.compile(r"\b(?:class|interface|enum|record)\s+([A-Z]\w*)")


def declared_package(source: str) -> str | None:
    """The `package a.b.c;` a Java file declares, if any."""
    match = _PACKAGE.search(source)
    return match.group(1) if match else None


def declared_types(source: str) -> set[str]:
    """Class, interface, enum and record names a Java file declares (a quick text scan)."""
    return set(_DECLARED_TYPE.findall(source))


def java_files(sources: Iterable[Path]) -> Iterator[tuple[Path, str]]:
    """The Java files among these that can be read, with their text."""
    for path in sources:
        if path.suffix == ".java":
            try:
                yield path, path.read_text(encoding="utf-8-sig", errors="replace")
            except OSError:
                continue
