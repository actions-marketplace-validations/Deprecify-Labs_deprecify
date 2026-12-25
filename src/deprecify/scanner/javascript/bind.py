"""Layer 5: bind names from patterns, parameters and assignments."""

from __future__ import annotations

from tree_sitter import Node

from deprecify.scanner.javascript.bindings import Binding, Scope, Sdk, member_of
from deprecify.scanner.javascript.syntax import named, node_text, string_value
from deprecify.scanner.javascript.values import Values


class Binder(Values):
    def _bind(self, pattern: Node | None, binding: Binding, scope: Scope | None = None) -> None:
        """Bind every name in `pattern` (`x`, `{ a, b: c }`, `[x, y]`)."""
        if pattern is None:
            return
        scope = scope or self._scope
        kind = pattern.type
        if kind in ("identifier", "shorthand_property_identifier_pattern"):
            scope.names[node_text(pattern)] = binding
        elif kind == "object_pattern":
            for child in named(pattern):
                if child.type == "shorthand_property_identifier_pattern":
                    self._bind(child, member_of(binding, node_text(child)), scope)
                elif child.type == "pair_pattern":
                    key = child.child_by_field_name("key")
                    name = (
                        string_value(key)
                        if key is not None and key.type == "string"
                        else node_text(key)
                    )
                    self._bind(child.child_by_field_name("value"), member_of(binding, name), scope)
                elif child.type == "object_assignment_pattern":
                    left = child.child_by_field_name("left")
                    self._bind(left, member_of(binding, node_text(left)), scope)
                elif child.type == "rest_pattern":
                    self._bind_all(child, scope)
        elif kind == "assignment_pattern":
            self._bind(pattern.child_by_field_name("left"), binding, scope)
        else:  # array patterns, rest elements: the names are known but not SDK objects
            self._bind_all(pattern, scope)

    def _bind_all(self, pattern: Node, scope: Scope) -> None:
        stack = [pattern]
        while stack:
            node = stack.pop()
            if node.type in ("identifier", "shorthand_property_identifier_pattern"):
                scope.names[node_text(node)] = None
            else:
                stack.extend(named(node))

    def _bind_params(self, function: Node, scope: Scope) -> None:
        single = function.child_by_field_name("parameter")  # x => ...
        if single is not None:
            self._bind(single, None, scope)
        for param in named(function.child_by_field_name("parameters")):
            if param.type in ("required_parameter", "optional_parameter"):
                binding = self._type_binding(param.child_by_field_name("type"))
                self._bind(param.child_by_field_name("pattern"), binding, scope)
            else:
                self._bind(param, None, scope)

    def _assign_name(self, name: str, binding: Binding, value: Node | None) -> None:
        """Assign to an existing variable wherever it was declared."""
        scope = self._find_scope(name) or self._scope
        placeholder = value is not None and node_text(value) in ("null", "undefined")
        if binding is None and placeholder and isinstance(scope.names.get(name), Sdk):
            return  # `client = null` placeholders keep an earlier SDK binding
        scope.names[name] = binding
