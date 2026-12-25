"""Layer 7: what each lambda parameter is handed by the call it is passed to."""

from __future__ import annotations

from tree_sitter import Node

from deprecify.scanner.java.bindings import Scope, Sdk
from deprecify.scanner.java.containers import COMPARATORS, ELEMENT_LAMBDAS
from deprecify.scanner.java.declarations import Declarations
from deprecify.scanner.java.syntax import named, node_text


class Lambdas(Declarations):
    def _visit_lambda_expression(self, node: Node) -> None:
        """Lambda parameters get what the call they're passed to hands them, if known."""
        params = node.child_by_field_name("parameters")
        given = self.lambda_params.pop(node.id, [])
        scope = Scope("method")
        if params is not None and params.type == "identifier":  # x -> ...
            names = [params]
        elif params is not None and params.type == "inferred_parameters":  # (a, b) -> ...
            names = [c for c in named(params) if c.type == "identifier"]
        else:  # (Type x, Type y) -> ...: declared types win
            names = []
            self._bind_params(params, scope)
            for index, param in enumerate(named(params)):
                type_node = param.child_by_field_name("type")
                name = param.child_by_field_name("name")
                if node_text(type_node) == "var" and name is not None and index < len(given):
                    scope.names[node_text(name)] = given[index]
        for index, name in enumerate(names):
            scope.names[node_text(name)] = given[index] if index < len(given) else None
        self.scopes.append(scope)
        self.visit(node.child_by_field_name("body"))
        self.scopes.pop()

    def _bind_lambdas(self, node: Node) -> None:
        """Work out what each lambda argument of a call is handed, before visiting it.

        `x.forEach(m -> ...)`, `future.thenAccept(r -> ...)`: the receiver's elements.
        `s3.putObject(b -> b.bucket(name), body)`: an SDK callback, handed an SDK object.
        """
        arguments = node.child_by_field_name("arguments")
        lambdas = [a for a in named(arguments) if a.type == "lambda_expression"]
        if not lambdas:
            return
        name = node_text(node.child_by_field_name("name"))
        obj = node.child_by_field_name("object")
        if name in ELEMENT_LAMBDAS:
            element = self._element_of(obj) if obj is not None else None
            if element is not None:  # only the first lambda: subscribe(onValue, onError)
                count = 2 if name in COMPARATORS else 1
                self.lambda_params[lambdas[0].id] = [element] * count
            return
        callee = self._resolve(node) if obj is not None else None
        if callee is not None:
            given = Sdk(callee.api, callee.symbol.removesuffix("()") + "(λ)", derived=True)
            for lam in lambdas:
                self.lambda_params[lam.id] = [given]
