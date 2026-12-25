"""The checks on JavaScript and TypeScript. A file is only parsed when a word in it makes one
possible."""

from __future__ import annotations

import re
from collections.abc import Iterator

from tree_sitter import Node, Parser

from deprecify.scanner.javascript.grammar import grammar_for
from deprecify.yourcode.javascript_queries import JavaScriptFlow
from deprecify.yourcode.model import Hit
from deprecify.yourcode.trees import excused, inside, line, outermost, text

MAYBE_QUERY = re.compile(r"\b(?:select|insert\s+into|update|delete\s+from)\b", re.I)
MAYBE_SENT = re.compile(r"\b(?:req|request|ctx)\.\w+|\{\s*(?:query|params|body)\b")
MAYBE_OFF = re.compile(
    r"rejectUnauthorized\W{1,3}\s*false|strictSSL\W{1,3}\s*false|NODE_TLS_REJECT_UNAUTHORIZED"
)
RUNS = {"query", "execute", "raw", "all", "get", "run", "exec", "each", "prepare", "unsafe",
        "$queryRawUnsafe", "$executeRawUnsafe", "$queryRaw", "whereRaw"}  # fmt: skip
FUNCTIONS = {"function_declaration", "function_expression", "arrow_function", "method_definition",
             "generator_function_declaration"}  # fmt: skip
CHECKS = re.compile(r"^(includes|test|has|indexOf|hasOwnProperty|exec|match)$|^is[A-Z]|valid|allow"
                    r"|sanit|escape|quote|check|clean|permit", re.I)  # fmt: skip
GIVEN = {"query", "params", "body", "searchParams"}


def _names(pattern: Node | None) -> Iterator[str]:
    """The names that `const { id, name: other = "" } = …` or a parameter makes."""
    kinds = ("identifier", "shorthand_property_identifier_pattern")
    yield from (text(n) for n in inside(pattern) if n.type in kinds) if pattern else ()


def _checked(function: Node) -> set[str]:
    found = set()
    for call in (n for n in inside(function) if n.type == "call_expression"):
        name = text(call.child_by_field_name("function")).rpartition(".")[2]
        if CHECKS.search(name):
            given = call.child_by_field_name("arguments")
            found |= {text(n) for n in given.named_children if n.type == "identifier"}
    return found


def _queries(function: Node) -> Iterator[Node]:
    flow = JavaScriptFlow(set(), _checked(function))
    for node in inside(function):
        field = node.child_by_field_name
        if node.type in FUNCTIONS:
            given = list(_names(field("parameters") or field("parameter")))
            for name in given:
                flow.forget(name)
            flow.sent |= {n for n in given if n in GIVEN and "{" in text(field("parameters"))}
        elif node.type == "variable_declarator" and field("value"):
            for name in _names(field("name")):
                flow.set(name, field("value"))
        elif node.type in ("assignment_expression", "augmented_assignment_expression"):
            if field("left").type == "identifier":
                more = node.type.startswith("augmented")
                flow.set(text(field("left")), field("right"), more)
        elif node.type == "call_expression" and field("arguments").type == "arguments":
            name = text(field("function")).rpartition(".")[2]
            first = next(iter(field("arguments").named_children), None)
            if name in RUNS and first is not None and flow.query(first):
                yield node


def _off(node: Node) -> bool:
    field = node.child_by_field_name
    if node.type == "pair" and text(field("value")) == "false":
        name = text(field("key")).strip("'\"")
        return name in ("rejectUnauthorized", "strictSSL") and not excused(node)
    if node.type == "assignment_expression":
        name = text(field("left")).rstrip("'\"]")
        zero = text(field("right")).strip("'\"") == "0"
        return name.endswith("NODE_TLS_REJECT_UNAUTHORIZED") and zero and not excused(node)
    return False


def look(source: str, file: str) -> Iterator[Hit]:
    runs = MAYBE_SENT.search(source) and MAYBE_QUERY.search(source)
    off = MAYBE_OFF.search(source)
    language = grammar_for(file)
    if not (runs or off) or language is None:
        return
    root = Parser(language).parse(source.encode("utf-8")).root_node
    if runs:
        for function in outermost(root, FUNCTIONS):
            for found in _queries(function):
                yield Hit(
                    "sql", file, line(found), text(found.child_by_field_name("function"))[-60:]
                )
    if off:
        yield from (Hit("tls-off", file, line(n), text(n)[:80]) for n in inside(root) if _off(n))
