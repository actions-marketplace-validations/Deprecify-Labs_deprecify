"""The checks on Java. A file is only parsed when a word in it makes one possible."""

from __future__ import annotations

import re
from collections.abc import Iterator

from tree_sitter import Node, Parser

from deprecify.scanner.java import JAVA
from deprecify.yourcode.java_queries import JavaFlow, builder, checked, sent
from deprecify.yourcode.model import Hit
from deprecify.yourcode.trees import excused, inside, line, text

MAYBE_QUERY = re.compile(r"\"\W*(?:select|insert\s+into|update|delete\s+from)\b", re.I)
MAYBE_SENT = re.compile(r"getParameter\(|getQueryString\(|getHeader\(|@\w*(?:Param|PathVariable)\b")
MAYBE_OFF = re.compile(r"NoopHostnameVerifier|ALLOW_ALL_HOSTNAME|checkServerTrusted|HostnameVerif")
NAMED = {"method_declaration": "checkServerTrusted accepts everything",
         "lambda_expression": "HostnameVerifier accepts every name"}  # fmt: skip
RUNS = {"executeQuery", "executeUpdate", "execute", "prepareStatement", "createQuery", "update",
        "createNativeQuery", "query", "queryForList", "queryForObject", "queryForMap",
        "createSQLQuery", "addBatch"}  # fmt: skip


def _queries(method: Node) -> Iterator[Node]:
    flow = JavaFlow(sent(method), checked(method))
    for node in inside(method):
        field = node.child_by_field_name
        if node.type == "variable_declarator" and field("value"):
            flow.set(text(field("name")), field("value"))
        elif node.type == "assignment_expression" and field("left").type == "identifier":
            flow.set(text(field("left")), field("right"), text(field("operator")) == "+=")
        elif node.type == "method_invocation":
            given, name = field("arguments").named_children, text(field("name"))
            if name == "append" and builder(node):
                flow.set(builder(node), node, more=True)
            elif name in RUNS and given and flow.query(given[0]):
                yield node


def _off(node: Node) -> bool:
    if node.type == "method_declaration":  # a trust manager that accepts every certificate
        body = node.child_by_field_name("body")
        named = text(node.child_by_field_name("name")) == "checkServerTrusted"
        told = [n for n in body.named_children if "comment" not in n.type] if body else [body]
        return named and not told and not excused(node)
    if node.type == "field_access":
        name = text(node)
        off = name.endswith(("NoopHostnameVerifier.INSTANCE", ".ALLOW_ALL_HOSTNAME_VERIFIER"))
        return off and not excused(node)
    if node.type == "lambda_expression" and text(node.child_by_field_name("body")) == "true":
        return "ostnameVerif" in text(node.parent.parent)[:300] and not excused(node)
    return False


def look(source: str, file: str) -> Iterator[Hit]:
    runs = MAYBE_SENT.search(source) and MAYBE_QUERY.search(source)
    off = MAYBE_OFF.search(source)
    if not runs and not off:
        return
    for node in inside(Parser(JAVA).parse(source.encode("utf-8")).root_node):
        if runs and node.type == "method_declaration":
            for found in _queries(node):
                yield Hit("sql", file, line(found), text(found.child_by_field_name("name")))
        if off and _off(node):
            yield Hit("tls-off", file, line(node), NAMED.get(node.type) or text(node)[-60:])
