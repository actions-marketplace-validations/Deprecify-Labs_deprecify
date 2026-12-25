"""The checks on Python code. A file is only parsed when a word in it makes one possible."""

from __future__ import annotations

import ast
import re
from collections.abc import Iterator

from deprecify.yourcode.model import HERE, OPTION, WANTED, Hit
from deprecify.yourcode.python_flow import queries
from deprecify.yourcode.python_walk import Function

MAYBE_QUERY = re.compile(r"\b(execute\w*|raw|read_sql\w*|fetch\w*|exec_driver_sql)\(")
MAYBE_OFF = re.compile(r"verify\w*\W{0,3}[=:]\s*False|CERT_NONE|_create_unverified|ssl\s*=\s*False")
OFF = {"verify", "ssl", "verify_ssl"}
ASKS = {"get", "post", "put", "patch", "delete", "head", "options", "request", "send", "stream",
        "Client", "AsyncClient", "Session", "urlopen", "ws_connect", "TCPConnector"}  # fmt: skip


def _off(node: ast.AST, web: bool) -> str:
    """The rule for a check that this switches off, or ""."""
    match node:
        case ast.Attribute(attr="_create_unverified_context"):
            return "tls-off"
        case ast.Assign(targets=[ast.Attribute(attr="verify_mode")], value=value):
            return "tls-off" if ast.unparse(value).endswith("CERT_NONE") else ""
        case ast.Assign(targets=[ast.Attribute(attr="verify")], value=ast.Constant(value=False)):
            return "tls-off" if web else ""
        case ast.Call(func=ast.Attribute(attr=name) | ast.Name(id=name)):
            given = {k.arg: k.value for k in node.keywords}
            off = {k for k, v in given.items() if isinstance(v, ast.Constant) and v.value is False}
            to = " ".join(str(n.value) for n in ast.walk(node) if isinstance(n, ast.Constant))
            if name in ASKS and web and off & OFF:
                return "" if HERE.search(to) else "tls-off"
    return ""


def _named(node: ast.AST) -> str:
    """The setting in a few letters: a report without code in it shows this too."""
    if isinstance(node, ast.Call):
        return next(f"{k.arg}=False" for k in node.keywords if k.arg in OFF
                    and isinstance(k.value, ast.Constant) and k.value.value is False)  # fmt: skip
    return ast.unparse(node.value if isinstance(node, ast.Assign) else node)[-60:]


def _wanted(tree: ast.AST) -> set[ast.AST]:
    """What only runs when somebody asks for it: `if not verify_ssl:` and the like."""
    found: set[ast.AST] = set()
    for node in ast.walk(tree):
        asks = isinstance(node, ast.If | ast.IfExp) and WANTED.search(ast.unparse(node.test))
        if asks or (isinstance(node, Function) and OPTION.search(ast.unparse(node))):
            found.update(ast.walk(node))
    return found


def look(text: str, file: str) -> Iterator[Hit]:
    asks = "request" in text or re.search(r"@\w+\.(get|post|put|patch|delete|route)\(", text)
    runs, off = asks and MAYBE_QUERY.search(text), MAYBE_OFF.search(text)
    if not runs and not off:
        return
    tree = ast.parse(text)
    web = bool(re.search(r"\b(requests|httpx|aiohttp|urllib|websockets)\b", text))
    wanted = _wanted(tree) if off else set()
    for node in ast.walk(tree):
        if runs and isinstance(node, Function):
            for found in queries(node):
                yield Hit("sql", file, found.lineno, ast.unparse(found.func)[-60:])
        if off and node not in wanted and (rule := _off(node, web)):
            yield Hit(rule, file, node.lineno, _named(node))
