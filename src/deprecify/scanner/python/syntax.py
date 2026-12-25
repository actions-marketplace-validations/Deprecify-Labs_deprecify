"""Constants and helpers that read Python syntax trees without any scope."""

from __future__ import annotations

import ast

HTTP_VERBS = {"get", "post", "put", "patch", "delete", "head", "options", "request"}
URL_KEYWORDS = {"url", "base_url"}
URL_FUNCTIONS = {"urlopen", "Request", "Client", "AsyncClient", "ClientSession"}
TYPING_WRAPPERS = {"Optional", "Union", "Annotated", "ClassVar", "Final"}


def dotted(node: ast.AST) -> list[str] | None:
    """`a.b.c` -> ["a", "b", "c"]; anything that isn't a plain name chain -> None."""
    parts: list[str] = []
    while isinstance(node, ast.Attribute):
        parts.append(node.attr)
        node = node.value
    if isinstance(node, ast.Name):
        parts.append(node.id)
        return list(reversed(parts))
    if isinstance(node, ast.Call):  # e.g. OpenAI().chat.completions.create
        inner = dotted(node.func)
        if inner is None:
            return None
        inner[-1] += "()"
        return inner + list(reversed(parts))
    return None


def wrapped(annotation: ast.Subscript) -> list[ast.AST]:
    """The types in Optional[...], Annotated[...] and the like. None for any other generic type."""
    wrapper = dotted(annotation.value)
    if not wrapper or wrapper[-1] not in TYPING_WRAPPERS:
        return []
    inner = annotation.slice
    items = inner.elts if isinstance(inner, ast.Tuple) else [inner]
    return items[:1] if wrapper[-1] == "Annotated" else items


def is_none(node: ast.AST | None) -> bool:
    return isinstance(node, ast.Constant) and node.value is None


def self_param(func: ast.FunctionDef | ast.AsyncFunctionDef) -> str | None:
    """The name a method uses for its instance or class, if it has one."""
    for decorator in func.decorator_list:
        if isinstance(decorator, ast.Name) and decorator.id == "staticmethod":
            return None
    params = func.args.posonlyargs + func.args.args
    return params[0].arg if params else None


def all_params(args: ast.arguments) -> list[ast.arg]:
    params = args.posonlyargs + args.args + args.kwonlyargs
    return params + [a for a in (args.vararg, args.kwarg) if a is not None]
