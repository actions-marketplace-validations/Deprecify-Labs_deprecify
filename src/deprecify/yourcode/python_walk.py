"""Going through the statements of one Python function, in the order they run."""

from __future__ import annotations

import ast
import re
from collections.abc import Iterator

Function = ast.FunctionDef | ast.AsyncFunctionDef

CHECKS = re.compile(
    r"^(is_|full)?match$|^is_|valid|allow|sanit|escape|quote|check|clean|permit", re.I
)


def steps(body: list[ast.stmt]) -> Iterator[ast.stmt]:
    """Every statement in order, without those of a function inside."""
    for step in body:
        yield step
        if isinstance(step, Function | ast.ClassDef):
            continue
        for part in ("body", "orelse", "finalbody"):
            yield from steps(getattr(step, part, []))
        for handler in getattr(step, "handlers", []):
            yield from steps(handler.body)


def own(step: ast.stmt) -> Iterator[ast.AST]:
    """The expressions of a statement itself, not those of the statements inside it."""
    todo = [c for c in ast.iter_child_nodes(step) if not isinstance(c, ast.stmt)]
    while todo:
        yield (node := todo.pop())
        todo += [c for c in ast.iter_child_nodes(node) if not isinstance(c, ast.stmt)]


def checked(all_steps: list[ast.stmt]) -> set[str]:
    """Names that are compared with a list of allowed ones, or given to something that checks."""
    found = set()
    for node in (n for step in all_steps for n in own(step)):
        if isinstance(node, ast.Compare) and isinstance(node.ops[0], ast.In | ast.NotIn):
            found |= {n.id for n in ast.walk(node.left) if isinstance(n, ast.Name)}
            found.add(ast.unparse(node.left))  # request.args.get("sort") in ("name", "date")
        if isinstance(node, ast.Call):
            name = ast.unparse(node.func).rpartition(".")[2]
            if CHECKS.search(name):
                found |= {a.id for a in node.args if isinstance(a, ast.Name)}
            owner = node.func.value if isinstance(node.func, ast.Attribute) else None
            if name.startswith("is") and isinstance(owner, ast.Name):  # value.isdigit()
                found.add(owner.id)
    return found
