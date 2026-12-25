"""Layer 11: calls and `new` expressions, one site per call chain."""

from __future__ import annotations

from tree_sitter import Node

from deprecify.scanner.javascript.constants import BODY_METHODS, PROMISE_METHODS, VALUE_METHODS
from deprecify.scanner.javascript.http import Http
from deprecify.scanner.javascript.syntax import property_name, unwrap_up


class Calls(Http):
    def _chained(self, node: Node) -> bool:
        """True when a call is the inside of a longer chain, e.g. `a.b()` in `a.b().c()`."""
        outer, parent = unwrap_up(node)
        if parent is None or parent.type != "member_expression":
            return False
        if parent.child_by_field_name("object") != outer:
            return False
        if property_name(parent) in PROMISE_METHODS:
            return False  # client.x.create().then(...) is still the create() call
        grand = parent.parent
        return grand is not None and grand.type in ("call_expression", "member_expression")

    def _plain(self, function: Node | None) -> bool:
        """A JavaScript built-in on a value an SDK gave: `choices.map(...)`, `r.arrayBuffer()`."""
        if function is None or function.type != "member_expression":
            return False
        method = property_name(function)
        if method in BODY_METHODS:
            return True
        receiver = self._resolve(function.child_by_field_name("object"))
        if receiver is None or method not in VALUE_METHODS:
            return False
        return "()" in receiver.symbol and not receiver.symbol.endswith(")")  # a field

    def _visit_call_expression(self, node: Node) -> None:
        function = node.child_by_field_name("function")
        args = node.child_by_field_name("arguments")
        module = self._module_call(node)
        if module is not None:
            how = "import" if function is not None and function.type == "import" else "require"
            self._add(module.api, node, f'{how}("{module.symbol}")', "import")
            return
        resolved = self._resolve(function)
        if resolved is not None:
            promise = function is not None and property_name(function) in PROMISE_METHODS
            if not promise and not self._plain(function) and not self._chained(node):
                self._add(resolved.api, node, resolved.symbol, "call")
        else:
            self._record_http(node, function, args)
        if function is not None and function.type in ("member_expression", "subscript_expression"):
            self.visit(function.child_by_field_name("object"))
        else:
            self.visit(function)
        self.visit(args)

    def _visit_new_expression(self, node: Node) -> None:
        constructor = node.child_by_field_name("constructor")
        args = node.child_by_field_name("arguments")
        resolved = self._resolve(constructor)
        if resolved is not None:
            if not self._chained(node):
                self._add(resolved.api, node, f"new {resolved.symbol}", "call")
        else:
            self._record_http(node, constructor, args)
        if constructor is not None and constructor.type == "member_expression":
            self.visit(constructor.child_by_field_name("object"))
        self.visit(args)
