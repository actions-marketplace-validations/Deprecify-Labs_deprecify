"""Layer 4: what a value or a type annotation binds a name to."""

from __future__ import annotations

from tree_sitter import Node

from deprecify.scanner.javascript.bindings import Binding, Module, Sdk, Text, member_of
from deprecify.scanner.javascript.constants import WRAPPERS
from deprecify.scanner.javascript.modules import target
from deprecify.scanner.javascript.strings import Strings
from deprecify.scanner.javascript.syntax import inside, named, node_text, string_value, unwrap


class Values(Strings):
    def _value_binding(self, node: Node | None) -> Binding:
        if node is None:
            return None
        kind = node.type
        if kind in WRAPPERS:
            return self._value_binding(unwrap(node))
        if kind == "ternary_expression":
            first = self._value_binding(node.child_by_field_name("consequence"))
            if isinstance(first, Sdk):
                return first
            return self._value_binding(node.child_by_field_name("alternative"))
        if kind == "binary_expression" and node_text(node.child_by_field_name("operator")) in (
            "||",
            "??",
            "&&",
        ):
            left = self._value_binding(node.child_by_field_name("left"))
            if isinstance(left, Sdk):
                return left
            right = self._value_binding(node.child_by_field_name("right"))
            if isinstance(right, Sdk):
                return right
        own = self._own_module(node)
        if own is not None:  # require("./openai"): the module, or its `module.exports = x`
            return own.get("=") or Module(tuple(own.items()))
        resolved = self._resolve(node)
        if resolved is not None:
            return resolved
        text = self._static_string(node)
        return Text(text) if text is not None else None

    def _own_module(self, node: Node) -> dict | None:
        function = node.child_by_field_name("function") if node.type == "call_expression" else None
        if function is None or node_text(function) != "require":
            return None
        args = named(node.child_by_field_name("arguments"))
        specifier = string_value(args[0]) if args else None
        return target(self.file, specifier, self.modules) if specifier else None

    def _type_binding(self, node: Node | None) -> Sdk | None:
        """`client: OpenAI`, `OpenAI | null` and `Stripe.Customer` mean an SDK object."""
        match node.type if node is not None else None:
            case "type_annotation" | "parenthesized_type":
                return self._type_binding(inside(node))
            case "union_type":
                return next(filter(None, map(self._type_binding, named(node))), None)
            case "generic_type":
                return self._type_binding(node.child_by_field_name("name"))
            case "type_identifier" | "nested_type_identifier" | "identifier":
                return self._named_type(node_text(node))
        return None

    def _named_type(self, name: str) -> Sdk | None:
        head, *rest = name.split(".")
        binding = self._lookup(head)
        if not isinstance(binding, Sdk):
            return None
        for part in rest:
            binding = member_of(binding, part)
        return Sdk(binding.api, binding.symbol + "()") if isinstance(binding, Sdk) else None
