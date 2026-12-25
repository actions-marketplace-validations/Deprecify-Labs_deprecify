"""Helpers that read tree-sitter nodes without any scope."""

from __future__ import annotations

from tree_sitter import Node

from deprecify.scanner.javascript.constants import WRAPPERS
from deprecify.scanner.tree import joined as joined  # shared by both scanners
from deprecify.scanner.tree import node_text as node_text


def named(node: Node | None) -> list[Node]:
    return [c for c in node.named_children if c.type != "comment"] if node is not None else []


def inside(node: Node) -> Node | None:
    """The first part of a node, such as the expression in `${path}`."""
    return next(iter(named(node)), None)


def unwrap(node: Node) -> Node | None:
    """The expression inside a wrapper such as `(x)`, `x!` or `x as T`."""
    return next(reversed(named(node)), None) if node.type == "type_assertion" else inside(node)


def string_value(node: Node | None) -> str | None:
    """The value of a plain string literal."""
    if node is None or node.type != "string":
        return None
    return node_text(node)[1:-1]


def property_name(node: Node) -> str | None:
    """`a.b` -> "b"; `a["b"]` -> "b"; anything computed -> None."""
    if node.type == "member_expression":
        return node_text(node.child_by_field_name("property")) or None
    if node.type == "subscript_expression":
        return string_value(node.child_by_field_name("index"))
    return None


def unwrap_up(node: Node) -> tuple[Node, Node | None]:
    """Climb out of wrapper expressions: returns (outermost wrapper, its parent)."""
    parent = node.parent
    while parent is not None and (
        parent.type in WRAPPERS - {"await_expression"}
        or (parent.type == "sequence_expression" and named(parent)[-1] == node)
    ):
        node, parent = parent, parent.parent
    return node, parent
