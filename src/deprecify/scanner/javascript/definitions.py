"""Layer 9: functions and classes."""

from __future__ import annotations

from tree_sitter import Node

from deprecify.scanner.javascript.bindings import Scope
from deprecify.scanner.javascript.members import ClassMembers
from deprecify.scanner.javascript.syntax import named, node_text


class Definitions(ClassMembers):
    def _function(self, node: Node, owner: Scope | None = None) -> None:
        kind = "arrow" if node.type == "arrow_function" else "function"
        scope = Scope(kind, owner=owner)
        self._bind_params(node, scope)
        for param in named(node.child_by_field_name("parameters")):
            self._record_types(param.child_by_field_name("type"))
        self._record_types(node.child_by_field_name("return_type"))
        name = node.child_by_field_name("name")
        if node.type in ("function_declaration", "generator_function_declaration") and name:
            self._scope.names[node_text(name)] = None
        body = node.child_by_field_name("body")
        if body is not None:
            self._deferred.append((body, [*self.scopes, scope]))

    def _visit_function_declaration(self, node: Node) -> None:
        self._function(node)

    _visit_generator_function_declaration = _visit_function_declaration
    _visit_function_expression = _visit_function_declaration
    _visit_function = _visit_function_declaration
    _visit_generator_function = _visit_function_declaration
    _visit_arrow_function = _visit_function_declaration
    _visit_method_definition = _visit_function_declaration  # methods of object literals

    def _visit_class_declaration(self, node: Node) -> None:
        for heritage in named(node):
            if heritage.type != "class_heritage":
                continue
            for clause in named(heritage):
                for expr in named(clause) if clause.type.endswith("_clause") else [clause]:
                    resolved = self._resolve(expr)
                    if resolved is not None:  # class Client extends OpenAI
                        self._reference(resolved.api, expr, resolved.symbol)
        scope = Scope("class")
        body = node.child_by_field_name("body")
        self.scopes.append(scope)
        self._collect_class_attrs(body, scope)
        for member in named(body):
            if member.type == "method_definition":
                self._function(member, owner=scope)
            elif member.type in ("public_field_definition", "field_definition"):
                self._record_types(member.child_by_field_name("type"))
                self.visit(member.child_by_field_name("value"))
            else:
                self.visit(member)
        self.scopes.pop()
        name = node.child_by_field_name("name")
        if name is not None and node.type != "class":
            self._scope.names[node_text(name)] = None

    _visit_abstract_class_declaration = _visit_class_declaration
    _visit_class = _visit_class_declaration
