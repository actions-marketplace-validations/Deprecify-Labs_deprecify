"""Layer 7: declarations, assignments, `catch` and `for ... in/of`."""

from __future__ import annotations

from tree_sitter import Node

from deprecify.scanner.javascript.bindings import Sdk
from deprecify.scanner.javascript.imports import Importer
from deprecify.scanner.javascript.syntax import named, node_text, property_name


class Statements(Importer):
    def _visit_lexical_declaration(self, node: Node) -> None:
        for declarator in named(node):
            if declarator.type != "variable_declarator":
                continue
            value = declarator.child_by_field_name("value")
            self.visit(value)
            self._record_types(declarator.child_by_field_name("type"))
            binding = self._value_binding(value)
            if not isinstance(binding, Sdk):
                binding = self._type_binding(declarator.child_by_field_name("type")) or binding
            self._bind(declarator.child_by_field_name("name"), binding)

    _visit_variable_declaration = _visit_lexical_declaration

    def _visit_assignment_expression(self, node: Node) -> None:
        left = node.child_by_field_name("left")
        right = node.child_by_field_name("right")
        self.visit(right)
        binding = self._value_binding(right)
        if left is None:
            return
        if left.type == "identifier":
            self._assign_name(node_text(left), binding, right)
            return
        if left.type == "member_expression":
            obj = left.child_by_field_name("object")
            if obj is not None and obj.type == "this":
                attrs = self._this_attrs()
                if attrs is not None and binding is not None:
                    attrs[property_name(left) or ""] = binding
                return
            resolved = self._resolve(left)  # e.g. AWS.config.region = "..."
            if resolved is not None:
                self._reference(resolved.api, left, resolved.symbol)
                return
        self.visit(left)

    def _visit_catch_clause(self, node: Node) -> None:
        self._bind(node.child_by_field_name("parameter"), None)
        self.visit(node.child_by_field_name("body"))

    def _visit_for_in_statement(self, node: Node) -> None:
        self.visit(node.child_by_field_name("right"))
        self._bind(node.child_by_field_name("left"), None)
        self.visit(node.child_by_field_name("body"))
