"""Layer 3: what an assignment, annotation or unpacking binds a name to."""

from __future__ import annotations

import ast

from deprecify.scanner.python.bindings import Binding, Sdk, Text
from deprecify.scanner.python.resolve import Resolver
from deprecify.scanner.python.syntax import is_none, wrapped


class Binder(Resolver):
    def _value_binding(self, value: ast.AST | None) -> Binding:
        if value is None:
            return None
        if isinstance(value, ast.Await):
            return self._value_binding(value.value)
        if isinstance(value, ast.IfExp):
            first = self._value_binding(value.body)
            return first if isinstance(first, Sdk) else self._value_binding(value.orelse)
        if isinstance(value, ast.Call):
            resolved = self._resolve(value.func)
            return Sdk(resolved.api, resolved.symbol + "()") if resolved else None
        if isinstance(value, (ast.Name, ast.Attribute)):
            resolved = self._resolve(value)
            if resolved:
                return resolved
        text = self._static_string(value)
        return Text(text) if text is not None else None

    def _annotation_binding(self, annotation: ast.AST | None) -> Sdk | None:
        """`client: OpenAI` and `Optional[OpenAI]` mean an OpenAI instance."""
        if isinstance(annotation, ast.Constant) and isinstance(annotation.value, str):
            try:
                annotation = ast.parse(annotation.value, mode="eval").body
            except SyntaxError:
                return None
        if isinstance(annotation, ast.BinOp) and isinstance(annotation.op, ast.BitOr):
            left = self._annotation_binding(annotation.left)
            return left or self._annotation_binding(annotation.right)
        if isinstance(annotation, ast.Subscript):
            return next(filter(None, map(self._annotation_binding, wrapped(annotation))), None)
        if isinstance(annotation, (ast.Name, ast.Attribute)):
            resolved = self._resolve(annotation)
            return Sdk(resolved.api, resolved.symbol + "()") if resolved else None
        return None

    def _assign(self, target: ast.AST, binding: Binding, value: ast.AST | None = None) -> None:
        if isinstance(target, ast.Name):
            if binding is None and is_none(value) and isinstance(self._lookup(target.id), Sdk):
                return  # `client = None` placeholders keep an earlier SDK binding
            self._scope.names[target.id] = binding
        elif isinstance(target, ast.Attribute):
            attrs = (
                self._self_attrs(target.value.id) if isinstance(target.value, ast.Name) else None
            )
            if attrs is not None:
                if binding is not None:  # class-wide: later `self.x = None` doesn't erase it
                    attrs[target.attr] = binding
            else:
                resolved = self._resolve(target)  # e.g. openai.api_key = "..."
                if resolved:
                    self._add(resolved.api, target.lineno, resolved.symbol, "reference")
        elif isinstance(target, (ast.Tuple, ast.List)):
            pairs = (
                zip(target.elts, value.elts, strict=True)
                if isinstance(value, (ast.Tuple, ast.List)) and len(value.elts) == len(target.elts)
                else ((element, None) for element in target.elts)
            )
            for element, element_value in pairs:
                self._assign(element, self._value_binding(element_value), element_value)
        elif isinstance(target, ast.Starred):
            self._assign(target.value, None)
