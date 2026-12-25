"""Layer 5: what a value is: elements handed to lambdas, strings, declarations."""

from __future__ import annotations

from tree_sitter import Node

from deprecify.scanner.java.bindings import Binding, Sdk, Text
from deprecify.scanner.java.containers import NEW_ELEMENTS, SAME_ELEMENTS
from deprecify.scanner.java.resolve import Resolver
from deprecify.scanner.java.syntax import inside, joined, node_text

PIECES = ("string_fragment", "multiline_string_fragment", "escape_sequence")


class Values(Resolver):
    def _element_of(self, node: Node | None) -> Sdk | None:
        """What a lambda on `node` is handed: `matches` -> EmbeddingMatch, or for an SDK
        result of unknown type, `client.getProperties()[]` ("the value it delivers")."""
        if node is None:
            return None
        container = self._container(node)
        if container is not None:
            return container.element
        if node.type == "parenthesized_expression":
            return self._element_of(inside(node))
        if node.type == "method_invocation":
            name = node_text(node.child_by_field_name("name"))
            obj = node.child_by_field_name("object")
            if name in SAME_ELEMENTS and obj is not None:
                return self._element_of(obj)
            if name in NEW_ELEMENTS:
                return None
        value = self._resolve(node)
        if value is None:
            return None
        if value.element is not None:
            return value.element
        return Sdk(value.api, value.symbol + "[]", derived=True)

    def _static_string(self, node: Node | None) -> str | None:
        """Best-effort value of a string expression; a known prefix is enough for URLs."""
        if node is None:
            return None
        if node.type == "string_literal":
            return "".join(node_text(c) for c in node.children if c.type in PIECES)
        if node.type == "parenthesized_expression":
            return self._static_string(inside(node))
        if node.type == "binary_expression":
            added = node_text(node.child_by_field_name("operator")) == "+"
            return joined(node, self._static_string) if added else None
        binding = self._bound(node)
        return binding.value if isinstance(binding, Text) else None

    def _declared(self, type_node: Node | None, value: Node | None) -> Binding:
        """What a declaration binds.

        A declared type is the truth: `String s = sdk.call()` holds a String, not an
        SDK object. Only `var` takes its meaning from the value.
        """
        declared = self._declared_binding(type_node)
        if declared is not None:
            return declared
        text = self._static_string(value)
        if text is not None:
            return Text(text)
        if value is not None and (type_node is None or node_text(type_node) == "var"):
            return self._container(value) or self._resolve(value)
        return None
