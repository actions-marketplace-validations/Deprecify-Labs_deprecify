"""The fields a Python call sends: keyword arguments, and dicts written out in the call."""

from __future__ import annotations

import ast

from deprecify.links.sent import UNKNOWN, Sent

# Keyword arguments that set how a request is made rather than what it sends.
OPTIONS = {
    "extra_headers", "extra_query", "timeout", "api_key", "stripe_account", "stripe_version",
    "idempotency_key", "max_network_retries", "headers", "auth", "verify", "cookies",
    "allow_redirects", "proxies", "cert", "follow_redirects",
}  # fmt: skip
MERGED = {"extra_body", "params"}  # dicts whose keys are fields of the request itself
BODY = {"json", "data", "params", "content"}  # what requests and httpx send


def _fields(node: ast.AST) -> list[tuple[str | None, ast.AST]] | None:
    """The names and values of {"a": 1} and dict(a=1). A name is None for **other and computed
    keys. None for anything that isn't a dict written out."""
    if isinstance(node, ast.Dict):
        keys = (k.value if isinstance(k, ast.Constant) else None for k in node.keys)
        names = (key if isinstance(key, str) else None for key in keys)
        return list(zip(names, node.values, strict=True))
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "dict":
        return [(keyword.arg, keyword.value) for keyword in node.keywords]
    return None


def walk(node: ast.AST, prefix: str, sent: Sent) -> None:
    """Record the field paths a literal value spells out."""
    fields = _fields(node)
    if fields is not None:
        for name, value in fields:
            if name is None:
                sent.open.add(prefix)
                continue
            path = f"{prefix}.{name}" if prefix else name
            sent.paths.add(path)
            walk(value, path, sent)
    elif isinstance(node, ast.List | ast.Tuple):
        for item in node.elts:
            walk(item.value if isinstance(item, ast.Starred) else item, f"{prefix}[]", sent)
            if isinstance(item, ast.Starred):
                sent.open.add(f"{prefix}[]")
    elif isinstance(node, ast.Constant | ast.JoinedStr | ast.UnaryOp):
        sent.scalars.add(prefix)
    else:
        sent.open.add(prefix)  # a variable or a call: what it holds isn't known here


def _name(func: ast.AST) -> str:
    return func.attr if isinstance(func, ast.Attribute) else getattr(func, "id", "")


def python_sent(tree: ast.AST, line: int, method: str, http: bool) -> Sent:
    """What the call to `method` on `line` sends. UNKNOWN when it isn't there."""
    for node in ast.walk(tree):
        if isinstance(node, ast.Call) and node.lineno == line and _name(node.func) == method:
            sent = Sent()
            if http:
                _http_call(node, method, sent)
            else:
                _sdk_call(node, sent)
            return sent
    return UNKNOWN


def _http_call(call: ast.Call, method: str, sent: Sent) -> None:
    if len(call.args) >= 2 and method != "request":
        walk(call.args[1], "", sent)  # requests.post(url, data)
    for keyword in call.keywords:
        if keyword.arg is None:
            sent.open.add("")
        elif keyword.arg in BODY:
            walk(keyword.value, "", sent)


def _sdk_call(call: ast.Call, sent: Sent) -> None:
    written = any(isinstance(a, ast.Dict) for a in call.args) or any(
        k.arg not in OPTIONS for k in call.keywords
    )
    for argument in call.args:
        if isinstance(argument, ast.Dict):
            walk(argument, "", sent)  # client.customers.create({"email": ...})
        elif not isinstance(argument, ast.Constant) and not written:
            sent.open.add("")  # the whole request in a variable, or only an ID: can't tell
    for keyword in call.keywords:
        if keyword.arg is None:
            sent.open.add("")
        elif keyword.arg in MERGED:
            walk(keyword.value, "", sent)
        elif keyword.arg not in OPTIONS:
            sent.paths.add(keyword.arg)
            walk(keyword.value, keyword.arg, sent)
