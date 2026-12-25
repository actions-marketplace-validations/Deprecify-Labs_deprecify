"""Layer 2: resolve expressions and type names to SDK symbols."""

from __future__ import annotations

from tree_sitter import Node

from deprecify.known_apis import match_npm_import
from deprecify.scanner.javascript.base import Base
from deprecify.scanner.javascript.bindings import Binding, Sdk, member_of
from deprecify.scanner.javascript.constants import WRAPPERS
from deprecify.scanner.javascript.syntax import (
    named,
    node_text,
    property_name,
    string_value,
    unwrap,
)


class Resolver(Base):
    def _module_call(self, node: Node) -> Sdk | None:
        """`require("openai")` or `import("openai")`: the package itself."""
        if node.type != "call_expression":
            return None
        function = node.child_by_field_name("function")
        if function is None:
            return None
        if function.type != "import" and not (
            function.type == "identifier" and node_text(function) == "require"
        ):
            return None
        args = named(node.child_by_field_name("arguments"))
        specifier = string_value(args[0]) if args else None
        api = match_npm_import(specifier) if specifier else None
        return Sdk(api, specifier) if api is not None and specifier else None

    def _bound(self, node: Node) -> Binding:
        """What a name, or a field written `this.name`, is bound to."""
        if node.type == "identifier":
            return self._lookup(node_text(node))
        obj, name = node.child_by_field_name("object"), property_name(node)
        attrs = self._this_attrs() if obj is not None and obj.type == "this" else None
        return attrs.get(name) if attrs is not None and name is not None else None

    def _resolve(self, node: Node | None) -> Sdk | None:
        """Resolve an expression such as `client.chat.completions` to an SDK symbol."""
        match node.type if node is not None else None:
            case "identifier":
                binding = self._bound(node)
                return binding if isinstance(binding, Sdk) else None
            case "sequence_expression":  # (0, core_1.safeJSON)(x) in compiled TypeScript
                return self._resolve(next(reversed(named(node)), None))
            case "member_expression" | "subscript_expression":
                return self._member(node)
            case "call_expression":
                return self._module_call(node) or self._made(node.child_by_field_name("function"))
            case "new_expression":
                return self._made(node.child_by_field_name("constructor"))
            case kind if kind in WRAPPERS:
                return self._resolve(unwrap(node))
        return None

    def _made(self, function: Node | None) -> Sdk | None:
        """What a call or `new` gives."""
        base = self._resolve(function)
        return Sdk(base.api, base.symbol + "()") if base else None

    def _member(self, node: Node) -> Sdk | None:
        name, obj = property_name(node), node.child_by_field_name("object")
        if name is None or obj is None:
            return None
        found = self._bound(node) if obj.type == "this" else member_of(self._resolve(obj), name)
        return found if isinstance(found, Sdk) else None

    def _record_types(self, node: Node | None) -> None:
        """Record qualified SDK type names such as `Anthropic.Beta.BetaMessage` as references.

        A bare `OpenAI` type is already covered by its import.
        """
        stack = [node] if node is not None else []
        while stack:
            current = stack.pop()
            module = self._module_call(current)  # import("openai").OpenAI, in a type
            if module is not None:
                self._add(module.api, current, f'import("{module.symbol}")', "import")
                continue
            if current.type == "nested_type_identifier":
                head, *rest = node_text(current).split(".")
                binding = self._lookup(head)
                for part in rest:
                    binding = member_of(binding, part)
                if isinstance(binding, Sdk):
                    self._reference(binding.api, current, binding.symbol)
                continue
            stack.extend(named(current))
