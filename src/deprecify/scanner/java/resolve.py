"""Layer 4: resolve expressions to SDK symbols, and to containers of SDK objects."""

from __future__ import annotations

from tree_sitter import Node

from deprecify.scanner.java.bindings import Binding, Container, Sdk, instance
from deprecify.scanner.java.containers import ELEMENT_ACCESSORS, SAME_ELEMENTS
from deprecify.scanner.java.own import own_return
from deprecify.scanner.java.syntax import inside, node_text
from deprecify.scanner.java.types import Types


class Resolver(Types):
    def _bound(self, node: Node) -> Binding:
        """What a name, or a field written `this.name`, is bound to."""
        if node.type == "identifier":
            return self._lookup(node_text(node))[1]
        obj = node.child_by_field_name("object") if node.type == "field_access" else None
        if obj is None or obj.type != "this":
            return None
        return self._field(node_text(node.child_by_field_name("field")))

    def _container(self, node: Node | None) -> Container | None:
        """The container an expression evaluates to, e.g. `matches` or `matches.stream()`."""
        if node is None:
            return None
        if node.type == "parenthesized_expression":
            return self._container(inside(node))
        if node.type != "method_invocation":
            binding = self._bound(node)
            return binding if isinstance(binding, Container) else None
        obj = node.child_by_field_name("object")
        if obj is None or node_text(node.child_by_field_name("name")) not in SAME_ELEMENTS:
            return None
        inner = self._container(obj)
        if inner is not None:
            return inner
        value = self._resolve(obj)  # streamResponse.stream(), with a typed element
        return Container(value.element) if value is not None and value.element else None

    def _resolve(self, node: Node | None) -> Sdk | None:
        """Resolve an expression to an SDK symbol. `()` marks an instance or call result."""
        match node.type if node is not None else None:
            case "identifier":
                return self._named(node)
            case "parenthesized_expression":
                return self._resolve(inside(node))
            case "cast_expression":
                made = instance(self._type(node.child_by_field_name("type")))
                return made or self._resolve(node.child_by_field_name("value"))
            case "field_access":
                return self._member(node)
            case "method_invocation":
                return self._called(node)
            case "object_creation_expression":
                return instance(self._type(node.child_by_field_name("type")))
        return None

    def _named(self, node: Node) -> Sdk | None:
        name = node_text(node)
        found, binding = self._lookup(name)
        if found:
            return binding if isinstance(binding, Sdk) else None
        return self.types.get(name) or self.static_imports.get(name) or self._wildcard(name)

    def _member(self, node: Node) -> Sdk | None:
        """`ChatModel.GPT_4O`, `this.client` or `com.stripe.Stripe`."""
        obj = node.child_by_field_name("object")
        if obj is None or obj.type == "super":
            return None
        if obj.type == "this":
            binding = self._bound(node)
            return binding if isinstance(binding, Sdk) else None
        base = self._resolve(obj)
        if base is None:
            return self._qualified(node)
        return Sdk(base.api, f"{base.symbol}.{node_text(node.child_by_field_name('field'))}")

    def _called(self, node: Node) -> Sdk | None:
        """What a method call returns."""
        obj = node.child_by_field_name("object")
        name = node_text(node.child_by_field_name("name"))
        owned = own_return(self, obj, name)  # one of the project's own methods
        if owned is not None and (api := self._match(owned)) is not None:
            return Sdk(api, owned + "()")
        if obj is None:  # a statically imported method
            return instance(self.static_imports.get(name))
        container = self._container(obj)
        if container is not None:  # matches.get(0) is an element; matches.size() isn't SDK
            return container.element if name in ELEMENT_ACCESSORS else None
        base = self._resolve(obj)
        return Sdk(base.api, f"{base.symbol}.{name}()", derived=True) if base is not None else None
