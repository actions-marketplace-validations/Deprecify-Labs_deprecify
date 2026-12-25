"""Layer 12: static references and `instanceof`. This is the full visitor."""

from __future__ import annotations

from tree_sitter import Node

from deprecify.scanner.javascript.calls import Calls
from deprecify.scanner.javascript.syntax import node_text, property_name, unwrap_up


class Visitor(Calls):
    def _visit_member_expression(self, node: Node) -> None:
        resolved = self._resolve(node)
        if (
            resolved is not None
            and "()" not in resolved.symbol
            and property_name(node) != "default"
        ):
            # Static references such as Stripe.errors.StripeCardError. Accesses on
            # client objects are left out: they are usually the start of a call.
            outer, parent = unwrap_up(node)
            inside = parent is not None and (
                parent.child_by_field_name("object") == outer
                or parent.child_by_field_name("function") == outer
                or parent.child_by_field_name("constructor") == outer
            )
            if not inside:
                self._reference(resolved.api, node, resolved.symbol)
        self.visit(node.child_by_field_name("object"))

    _visit_subscript_expression = _visit_member_expression

    def _visit_binary_expression(self, node: Node) -> None:
        rights: list[Node] = []
        while node.type == "binary_expression":  # a loop, not recursion: chains can be long
            left, right = node.child_by_field_name("left"), node.child_by_field_name("right")
            if left is None or right is None:
                break
            if node_text(node.child_by_field_name("operator")) == "instanceof":
                resolved = self._resolve(right)
                if resolved is not None and right.type == "identifier":
                    self._reference(resolved.api, right, resolved.symbol)
            rights.append(right)
            node = left
        self.visit(node)
        for right in reversed(rights):
            self.visit(right)
