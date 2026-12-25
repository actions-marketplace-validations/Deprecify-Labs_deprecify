"""How Java takes what a user sends, and puts text together."""

from __future__ import annotations

import re

from tree_sitter import Node

from deprecify.yourcode.flow import Flow
from deprecify.yourcode.trees import inside, text

SENT = re.compile(r"@(?:RequestParam|PathVariable|RequestHeader|CookieValue|QueryParam|PathParam"
                  r"|FormParam|HeaderParam)\b")  # fmt: skip
ASKS = {"getParameter", "getHeader", "getQueryString"}
REQUEST = re.compile(
    r"(req|request)$|Request\(\)$", re.I
)  # another class can have a getParameter too
SAME = {"trim", "toLowerCase", "toUpperCase", "toString", "strip", "concat"}
PUTS = {"format", "concat", "formatted", "append"}
CHECKS = {"contains", "containsKey", "matches", "isNumeric", "isDigits"}


def sent(method: Node) -> set[str]:
    """The parameters that the web framework fills with text from the request."""
    given = method.child_by_field_name("parameters")
    return {text(p.child_by_field_name("name")) for p in (given.named_children if given else [])
            if p.type == "formal_parameter" and SENT.search(text(p))
            and text(p.child_by_field_name("type")) == "String"}  # fmt: skip


def checked(method: Node) -> set[str]:
    """Names that are compared with what's allowed."""
    found = set()
    for call in (n for n in inside(method) if n.type == "method_invocation"):
        if text(call.child_by_field_name("name")) in CHECKS:
            owner, given = call.child_by_field_name("object"), call.child_by_field_name("arguments")
            found |= {text(n) for n in [owner, *given.named_children] if n is not None}
    return found


class JavaFlow(Flow):
    def named(self, node: Node) -> str:
        if node.type == "method_invocation" and text(node.child_by_field_name("name")) in SAME:
            return self.named(node.child_by_field_name("object") or node.named_children[0])
        return text(node) if node.type == "identifier" else ""

    def words(self, node: Node) -> str:
        return " ? ".join(text(n) for n in inside(node) if n.type == "string_fragment")

    def tainted(self, node: Node) -> bool:
        kind, field = node.type, node.child_by_field_name
        if kind == "identifier":
            return text(node) in self.sent
        if kind == "parenthesized_expression":
            return self.tainted(node.named_children[0])
        if kind == "binary_expression":
            plus = text(field("operator")) == "+"
            return plus and (self.tainted(field("left")) or self.tainted(field("right")))
        if kind == "ternary_expression":
            return self.tainted(field("consequence")) or self.tainted(field("alternative"))
        if kind == "object_creation_expression":  # new StringBuilder("SELECT ")
            return any(map(self.tainted, field("arguments").named_children))
        if kind == "method_invocation":
            name, owner, given = text(field("name")), field("object"), field("arguments")
            if name in ASKS and REQUEST.search(text(owner)):
                return True
            if name in PUTS and any(map(self.tainted, given.named_children)):
                return True
            return owner is not None and name in SAME | {"append"} and self.tainted(owner)
        return False


def builder(node: Node) -> str:
    """The name at the start of `name.append(…).append(…)`, a StringBuilder."""
    while node.type == "method_invocation" and text(node.child_by_field_name("name")) == "append":
        node = node.child_by_field_name("object") or node.named_children[0]
    return text(node) if node.type == "identifier" else ""
