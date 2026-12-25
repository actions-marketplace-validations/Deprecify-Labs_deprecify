"""Python: the calls in one function that run a query with a user's text in it."""

from __future__ import annotations

import ast
from collections.abc import Iterator

from deprecify.yourcode.python_queries import RUNS, PythonFlow, sent_by_path
from deprecify.yourcode.python_walk import Function, checked, own, steps


def queries(function: Function) -> Iterator[ast.AST]:
    every = list(steps(function.body))
    flow = PythonFlow(sent_by_path(function), checked(every))
    for step in every:
        for node in own(step):
            if (isinstance(node, ast.Call) and node.args and isinstance(node.func, ast.Attribute)
                    and node.func.attr in RUNS and flow.query(node.args[0])):  # fmt: skip
                yield node
        if isinstance(step, ast.Assign | ast.AnnAssign | ast.AugAssign) and step.value:
            targets = step.targets if isinstance(step, ast.Assign) else [step.target]
            for target in targets:
                if isinstance(target, ast.Name):
                    flow.set(target.id, step.value, isinstance(step, ast.AugAssign))
