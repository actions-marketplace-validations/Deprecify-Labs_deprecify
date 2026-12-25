"""How JavaScript and TypeScript take what a user sends, and put text together."""

from __future__ import annotations

import re

from tree_sitter import Node

from deprecify.yourcode.flow import Flow
from deprecify.yourcode.trees import inside, text

SENT = re.compile(r"^(?:\w+\.)?(?:req|request|ctx)\.(?:query|params|body|headers|cookies)$")
ASKS = re.compile(r"^(?:req|request)\.(?:json|text|formData|param|header)\(")
SAME = {"trim", "toLowerCase", "toUpperCase", "toString", "split", "join", "concat", "slice"}
THROUGH = {"await_expression", "parenthesized_expression", "as_expression",
           "non_null_expression", "satisfies_expression"}  # fmt: skip


class JavaScriptFlow(Flow):
    def named(self, node: Node) -> str:
        return text(node) if node.type == "identifier" else ""

    def words(self, node: Node) -> str:
        return " ? ".join(text(n) for n in inside(node) if n.type == "string_fragment")

    def tainted(self, node: Node) -> bool:
        kind, field = node.type, node.child_by_field_name
        if kind == "identifier":
            return text(node) in self.sent
        if kind in ("member_expression", "subscript_expression"):
            return bool(SENT.match(text(node))) or self.tainted(field("object"))
        if kind in THROUGH:
            return bool(node.named_children) and self.tainted(node.named_children[0])
        if kind == "template_string":
            holes = [c for c in node.named_children if c.type == "template_substitution"]
            return any(self.tainted(h.named_children[0]) for h in holes if h.named_children)
        if kind == "binary_expression" and text(field("operator")) in ("+", "||", "??"):
            return self.tainted(field("left")) or self.tainted(field("right"))
        if kind == "ternary_expression":
            return self.tainted(field("consequence")) or self.tainted(field("alternative"))
        if kind == "call_expression":
            called, given = field("function"), field("arguments")
            if ASKS.match(text(node)):
                return True
            if called.type == "member_expression":
                same = text(called.child_by_field_name("property")) in SAME
                return same and self.tainted(called.child_by_field_name("object"))
            return text(called) == "String" and any(map(self.tainted, given.named_children))
        return False
