"""How Python code takes what a user sends, and puts text together."""

from __future__ import annotations

import ast
import re

from deprecify.yourcode.flow import Flow

RUNS = {"execute", "executemany", "executescript", "raw", "read_sql", "read_sql_query", "fetch",
        "fetchrow", "fetchval", "exec_driver_sql"}  # fmt: skip
SENT = {"args", "form", "values", "json", "GET", "POST", "query_params", "path_params", "cookies",
        "headers", "data", "files", "query", "match_info", "rel_url", "params"}  # fmt: skip
ASKS = {"get_json", "get_argument", "get_query_argument", "get_body_argument"}
SAME = {"get", "strip", "lstrip", "rstrip", "lower", "upper", "title", "split", "decode", "join",
        "format", "getlist", "pop"}  # fmt: skip
ROUTES = {"get", "post", "put", "patch", "delete", "route", "websocket", "api_route"}


def _route(function: ast.AST) -> str | None:
    """The path of a web route, such as "/users/<name>"; None for any other function."""
    for made in getattr(function, "decorator_list", []):
        if (isinstance(made, ast.Call) and isinstance(made.func, ast.Attribute) and made.args
                and made.func.attr in ROUTES and isinstance(made.args[0], ast.Constant)
                and str(made.args[0].value).startswith("/")):  # fmt: skip
            return str(made.args[0].value)
    return None


def sent_by_path(function: ast.AST) -> set[str]:
    """The names in the path that reach the function as text."""
    path = _route(function)
    if path is None:
        return set()
    named = set(re.findall(r"[<{](?:(?:string|path):)?(\w+)(?::path)?[>}]", path))
    given = [*function.args.args, *function.args.kwonlyargs]
    return {a.arg for a in given if a.arg in named
            and (a.annotation is None or ast.unparse(a.annotation) == "str")}  # fmt: skip


class PythonFlow(Flow):
    def named(self, node: ast.AST) -> str:
        return node.id if isinstance(node, ast.Name) else ""

    def words(self, node: ast.AST) -> str:
        texts = [n for n in ast.walk(node)
                 if isinstance(n, ast.Constant) and isinstance(n.value, str)]  # fmt: skip
        return " ? ".join(t.value for t in sorted(texts, key=lambda t: (t.lineno, t.col_offset)))

    def query(self, node: ast.AST) -> bool:
        if isinstance(node, ast.Call) and node.args and ast.unparse(node.func).endswith("text"):
            return self.query(node.args[0])  # sqlalchemy.text("...")
        return super().query(node)

    def tainted(self, node: ast.AST) -> bool:
        match node:
            case ast.Name():
                return node.id in self.sent
            case ast.Attribute():
                return node.attr in SENT and _is_request(node.value)
            case ast.Call():
                return self._gives(node)
        return any(map(self.tainted, _parts(node)))

    def _gives(self, call: ast.Call) -> bool:
        """Whether what a call returns is text that a user sent."""
        if ast.unparse(call) in self.checked:
            return False
        match call:
            case ast.Call(func=ast.Attribute(attr=name, value=owner)) if name in SAME | ASKS:
                given = name in ("join", "format") and any(map(self.tainted, call.args))
                named = name == "format" and any(self.tainted(k.value) for k in call.keywords)
                return given or named or name in ASKS or self.tainted(owner)
            case ast.Call(func=ast.Name(id="str"), args=[inner]):
                return self.tainted(inner)
        return False


def _is_request(node: ast.AST) -> bool:
    """`request`, or `self.request`."""
    return "request" in (getattr(node, "id", ""), getattr(node, "attr", ""))


def _parts(node: ast.AST) -> list[ast.AST]:
    """The expressions that this one hands on or puts together."""
    match node:
        case ast.Subscript() | ast.Await():
            return [node.value]
        case ast.BoolOp():
            return node.values
        case ast.IfExp():
            return [node.body, node.orelse]
        case ast.BinOp(op=ast.Add() | ast.Mod()):
            return [node.left, node.right]
        case ast.Tuple() | ast.List():
            return node.elts
        case ast.JoinedStr():
            return [v.value for v in node.values if isinstance(v, ast.FormattedValue)]
    return []
