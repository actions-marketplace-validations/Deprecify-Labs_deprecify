"""Layer 2: turn expressions into SDK symbols and string constants."""

from __future__ import annotations

import ast

from deprecify.scanner.python.base import Base
from deprecify.scanner.python.bindings import Binding, Namespace, Sdk, Text
from deprecify.scanner.python.syntax import dotted


class Resolver(Base):
    def _resolve(self, node: ast.AST) -> Sdk | None:
        """Resolve an expression such as `client.chat.completions` to an SDK symbol."""
        parts = dotted(node)
        if not parts:
            return None
        head = parts[0]
        bare = head.removesuffix("()")

        if len(parts) > 1 and head == bare:
            attrs = self._self_attrs(bare)
            if attrs is not None:
                binding = attrs.get(parts[1].removesuffix("()"))
                if not isinstance(binding, Sdk):
                    return None
                symbol = binding.symbol + ("()" if parts[1].endswith("()") else "")
                return Sdk(binding.api, ".".join([symbol, *parts[2:]]))

        binding = self._lookup(bare)
        if isinstance(binding, Sdk):
            symbol = binding.symbol + ("()" if head.endswith("()") else "")
            return Sdk(binding.api, ".".join([symbol, *parts[1:]]))
        if isinstance(binding, Namespace) and head == bare:
            plain = [part.removesuffix("()") for part in parts]
            for module in sorted(binding.modules, key=len, reverse=True):
                prefix = module.split(".")
                if plain[: len(prefix)] == prefix:
                    return Sdk(binding.modules[module], ".".join(parts))
        return None

    def _bound(self, node: ast.Name | ast.Attribute) -> Binding:
        """What a name, or an attribute written `self.name`, is bound to."""
        if isinstance(node, ast.Name):
            return self._lookup(node.id)
        attrs = self._self_attrs(node.value.id) if isinstance(node.value, ast.Name) else None
        return attrs.get(node.attr) if attrs is not None else None

    def _static_string(self, node: ast.AST | None) -> str | None:
        """Best-effort value of a string expression; a known prefix is enough for URLs."""
        match node:
            case ast.Constant(value=str(text)):
                return text
            case ast.Name() | ast.Attribute():
                binding = self._bound(node)
                return binding.value if isinstance(binding, Text) else None
            case ast.JoinedStr():
                return self._f_string(node)
            case ast.BinOp(op=ast.Add()):
                left = self._static_string(node.left)
                return None if left is None else left + (self._static_string(node.right) or "")
            case ast.Call(args=[base, *_]):  # urljoin(BASE, "/v1/x")
                if (dotted(node.func) or [""])[-1] == "urljoin":
                    return self._static_string(base)
        return None

    def _f_string(self, node: ast.JoinedStr) -> str | None:
        text = ""
        for value in node.values:
            inner = value.value if isinstance(value, ast.FormattedValue) else value
            part = self._static_string(inner)
            if part is None:
                return text or None
            text += part
        return text
