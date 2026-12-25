"""Layer 3: the value of string expressions, for raw HTTP URLs."""

from __future__ import annotations

from tree_sitter import Node

from deprecify.scanner.javascript.bindings import Text
from deprecify.scanner.javascript.constants import WRAPPERS
from deprecify.scanner.javascript.resolve import Resolver
from deprecify.scanner.javascript.syntax import inside, joined, node_text, string_value, unwrap


class Strings(Resolver):
    def _static_string(self, node: Node | None) -> str | None:
        """Best-effort value of a string expression; a known prefix is enough for URLs."""
        match node.type if node is not None else None:
            case "string":
                return string_value(node)
            case "template_string":
                return self._template(node)
            case "identifier" | "member_expression":
                binding = self._bound(node)
                return binding.value if isinstance(binding, Text) else None
            case "binary_expression":
                return self._combined(node)
            case "ternary_expression":
                either = self._static_string(node.child_by_field_name("consequence"))
                return either or self._static_string(node.child_by_field_name("alternative"))
            case kind if kind in WRAPPERS:
                return self._static_string(unwrap(node))
        return None

    def _template(self, node: Node) -> str | None:
        """`https://api.openai.com/${path}`, up to the first part whose value isn't known."""
        text = ""
        for child in node.children:
            if child.type in ("string_fragment", "escape_sequence"):
                text += node_text(child)
            elif child.type == "template_substitution":
                part = self._static_string(inside(child))
                if part is None:
                    return text or None
                text += part
        return text

    def _combined(self, node: Node) -> str | None:
        operator = node_text(node.child_by_field_name("operator"))
        if operator == "+":
            return joined(node, self._static_string)
        if operator not in ("||", "??"):
            return None
        left = self._static_string(node.child_by_field_name("left"))
        if left is not None:
            return left
        return self._static_string(node.child_by_field_name("right"))  # env.BASE ?? "https://..."
