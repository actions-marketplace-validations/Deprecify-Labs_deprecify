"""Layer 8: find class fields and `this.x = ...` before any method body is read."""

from __future__ import annotations

from tree_sitter import Node

from deprecify.scanner.javascript.bindings import Scope, Sdk
from deprecify.scanner.javascript.constants import CLASSES, FUNCTIONS
from deprecify.scanner.javascript.statements import Statements
from deprecify.scanner.javascript.syntax import inside, named, node_text, property_name


class ClassMembers(Statements):
    def _collect_class_attrs(self, body: Node | None, scope: Scope) -> None:
        """Find fields and `this.x = ...` in every method before reading any of them."""
        getters: list[Node] = []
        for member in named(body):
            if member.type in ("public_field_definition", "field_definition"):
                self._collect_field(member, scope)
            elif member.type == "method_definition":
                method = Scope("function", owner=scope)
                self._bind_params(member, method)
                if node_text(member.child_by_field_name("name")) == "constructor":
                    self._collect_properties(member, method, scope)
                if any(c.type == "get" for c in member.children):
                    getters.append(member)  # read after every method has been seen
                else:
                    self.scopes.append(method)
                    self._collect_method(member.child_by_field_name("body"), method, scope)
                    self.scopes.pop()
        for member in getters:
            self._collect_getter(member, scope)

    def _collect_field(self, member: Node, scope: Scope) -> None:
        name = member.child_by_field_name("name") or member.child_by_field_name("property")
        binding = self._value_binding(member.child_by_field_name("value"))
        if not isinstance(binding, Sdk):
            binding = self._type_binding(member.child_by_field_name("type")) or binding
        if name is not None and binding is not None:
            scope.attrs[node_text(name)] = binding

    def _collect_properties(self, constructor: Node, method: Scope, scope: Scope) -> None:
        """constructor(private stripe: Stripe): a parameter that is a field too."""
        for param in named(constructor.child_by_field_name("parameters")):
            pattern = param.child_by_field_name("pattern")
            kept = any(c.type in ("accessibility_modifier", "readonly") for c in param.children)
            binding = method.names.get(node_text(pattern)) if kept and pattern else None
            if binding is not None:
                scope.attrs[node_text(pattern)] = binding

    def _collect_getter(self, member: Node, scope: Scope) -> None:
        """get client() { return this._client; }"""
        body = named(member.child_by_field_name("body"))
        if len(body) != 1 or body[0].type != "return_statement":
            return
        self.scopes.append(Scope("function", owner=scope))
        binding = self._value_binding(inside(body[0]))
        self.scopes.pop()
        name = node_text(member.child_by_field_name("name"))
        if binding is not None and name:
            scope.attrs.setdefault(name, binding)

    def _collect_method(self, body: Node | None, method: Scope, owner: Scope) -> None:
        """Walk a method in source order: local variables, then `this.x = ...`."""
        stack = list(reversed(named(body)))
        while stack:
            node = stack.pop()
            if node.type in ("lexical_declaration", "variable_declaration"):
                for declarator in named(node):
                    if declarator.type == "variable_declarator":  # const client = new OpenAI()
                        value = self._value_binding(declarator.child_by_field_name("value"))
                        self._bind(declarator.child_by_field_name("name"), value, method)
            elif node.type == "assignment_expression":
                left = node.child_by_field_name("left")
                obj = left.child_by_field_name("object") if left is not None else None
                if left is not None and left.type == "member_expression" and obj.type == "this":
                    binding = self._value_binding(node.child_by_field_name("right"))
                    if binding is not None:
                        owner.attrs.setdefault(property_name(left) or "", binding)
            if node.type not in FUNCTIONS - {"arrow_function"} and node.type not in CLASSES:
                stack.extend(reversed(named(node)))
