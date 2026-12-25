"""Small helpers for the trees that tree-sitter makes of JavaScript, TypeScript and Java."""

from __future__ import annotations

from collections.abc import Iterator

from tree_sitter import Node

from deprecify.yourcode.model import HERE, OPTION, WANTED

SCOPES = {"function_declaration", "function_expression", "arrow_function", "method_definition",
          "method_declaration"}  # fmt: skip


def text(node: Node | None) -> str:
    return node.text.decode("utf-8", errors="replace") if node is not None and node.text else ""


def inside(node: Node) -> Iterator[Node]:
    """A node and everything in it, in the order it's written."""
    todo = [node]
    while todo:
        yield (at := todo.pop())
        todo += reversed(at.named_children)


def line(node: Node) -> int:
    return node.start_point[0] + 1


def outermost(root: Node, kinds: set[str]) -> Iterator[Node]:
    """The functions that aren't inside another one."""
    todo = [root]
    while todo:
        at = todo.pop()
        if at.type in kinds:
            yield at
        else:
            todo += reversed(at.named_children)


def excused(node: Node) -> bool:
    """Whether a check that is off is only off on this computer, or when somebody asks for it."""
    at, near = node.parent, True
    while at is not None:
        if near and at.type.endswith(("statement", "declaration")):
            near = False
            if HERE.search(text(at)[:600]):
                return True
        if at.type in SCOPES and OPTION.search(text(at)):
            return True
        test = at.child_by_field_name("condition")
        if at.type == "switch_case":
            test = at.child_by_field_name("value")
        if test is not None and WANTED.search(text(test)):
            return True
        at = at.parent
    return False
