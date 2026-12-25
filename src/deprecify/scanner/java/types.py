"""Layer 3: what a type, a generic type or a fully qualified name refers to."""

from __future__ import annotations

from tree_sitter import Node

from deprecify.scanner.java.bindings import Container, Sdk
from deprecify.scanner.java.containers import CONTAINERS
from deprecify.scanner.java.imports import Importer
from deprecify.scanner.java.syntax import dotted_name, inside, named, node_text


class Types(Importer):
    def _type(self, node: Node | None) -> Sdk | None:
        """The SDK class a type names: `OpenAIClient`, `com.stripe.model.Charge`, `Optional<X>`."""
        if node is None:
            return None
        kind = node.type
        if kind == "type_identifier":
            name = node_text(node)
            return self.types.get(name) or self._wildcard(name)
        if kind == "scoped_type_identifier":
            parts = [node_text(c) for c in named(node) if c.type == "type_identifier"]
            if not parts:
                return None
            nested = named(node)[0]
            if nested.type == "scoped_type_identifier":  # a.b.C.D: flatten
                parts = node_text(node).replace(" ", "").split(".")
            head = self.types.get(parts[0]) or self._wildcard(parts[0])
            if head is not None:  # OpenAIOkHttpClient.Builder
                return Sdk(head.api, ".".join([head.symbol, *parts[1:]]))
            full = ".".join(parts)
            api = self._match(full)
            return Sdk(api, full) if api is not None else None
        if kind == "generic_type":
            return self._type(inside(node))
        if kind == "annotated_type":
            children = [c for c in named(node) if c.type not in ("annotation", "marker_annotation")]
            return self._type(children[0]) if children else None
        return None

    def _declared_binding(self, type_node: Node | None) -> Sdk | Container | None:
        """What a declared type says a value is.

        `OpenAIClient` is an SDK object; `PagedIterable<BlobItem>` is one that holds
        BlobItems; `List<EmbeddingMatch<TextSegment>>` and `Optional<ChatCompletion>`
        are containers of SDK objects. Anything else is not an SDK object.
        """
        if type_node is None:
            return None
        sdk = self._type(type_node)
        if sdk is not None:
            return Sdk(sdk.api, sdk.symbol + "()", element=self._type_argument(type_node))
        if type_node.type == "generic_type":
            raw = inside(type_node)
            if raw is not None and node_text(raw).rsplit(".", 1)[-1] in CONTAINERS:
                element = self._type_argument(type_node)
                return Container(element) if element is not None else None
        return None

    def _type_argument(self, type_node: Node) -> Sdk | None:
        """The first SDK type argument of a generic type, as an instance."""
        if type_node.type != "generic_type":
            return None
        arguments = next((c for c in named(type_node) if c.type == "type_arguments"), None)
        for argument in named(arguments):
            if argument.type == "wildcard":  # ? extends ChatMessage
                bounds = [c for c in named(argument) if c.type != "super"]
                argument = bounds[-1] if bounds else argument
            binding = self._declared_binding(argument)
            if isinstance(binding, Sdk):
                return binding
        return None

    def _qualified(self, node: Node) -> Sdk | None:
        """A fully qualified name such as `com.stripe.Stripe`, when no local name hides it."""
        dotted = dotted_name(node)
        if not dotted:
            return None
        if self._lookup(dotted.split(".")[0])[0]:
            return None
        api = self._match(dotted)
        return Sdk(api, dotted) if api is not None else None
