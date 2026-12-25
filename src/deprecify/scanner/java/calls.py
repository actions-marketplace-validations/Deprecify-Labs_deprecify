"""Layer 9: method calls, `new`, and raw HTTP calls, one site per call chain."""

from __future__ import annotations

from tree_sitter import Node

from deprecify.known_apis import MAVEN, api_for, match_url
from deprecify.scanner.java.constants import URL_METHODS, URL_TYPES
from deprecify.scanner.java.containers import JDK_VALUE_METHODS
from deprecify.scanner.java.jdk import JDK_METHODS
from deprecify.scanner.java.own import own_return
from deprecify.scanner.java.statements import Statements
from deprecify.scanner.java.syntax import named, node_text


class Calls(Statements):
    def _chained(self, node: Node) -> bool:
        """True when a call is the inside of a longer chain, e.g. `a.b()` in `a.b().c()`."""
        parent = node.parent
        while parent is not None and parent.type == "parenthesized_expression":
            node, parent = parent, parent.parent
        if parent is None or parent.child_by_field_name("object") != node:
            return False
        if parent.type == "method_invocation":  # x.call().toString() is still x.call()
            name = node_text(parent.child_by_field_name("name"))
            if name in JDK_METHODS or self._resolve(parent) is None:
                return False  # the chain stops being SDK here, e.g. typedStream.flatMap(...)
            if name in JDK_VALUE_METHODS and not self._chained(parent):
                value = self._resolve(node)  # x.getValue().length(): the use is getValue()
                return not (value is not None and value.derived)
            return True
        if (
            parent.type == "field_access"
        ):  # x.call().field.next() continues; x.call().length doesn't
            grand = parent.parent
            return (
                grand is not None
                and grand.type in ("method_invocation", "field_access")
                and grand.child_by_field_name("object") == parent
            )
        return False

    def _visit_method_invocation(self, node: Node) -> None:
        resolved = self._resolve(node)
        name = node_text(node.child_by_field_name("name"))
        if resolved is not None:
            obj = node.child_by_field_name("object")
            receiver = self._resolve(obj) if obj is not None else None
            plain_java = (
                name in JDK_METHODS
                or (name in JDK_VALUE_METHODS and receiver is not None and receiver.derived)
                or self._container(obj) is not None  # future.join() returns an SDK object
                or own_return(self, obj, name) is not None  # the project's own s3() factory
            )
            if not plain_java and not self._chained(node):
                self._add(resolved.api, node, resolved.symbol.removesuffix("()"), "call")
        else:
            self._record_http(node, name, node)
        self._bind_lambdas(node)
        self.visit(node.child_by_field_name("object"))
        self.visit(node.child_by_field_name("arguments"))

    def _visit_object_creation_expression(self, node: Node) -> None:
        type_node = node.child_by_field_name("type")
        resolved = self._type(type_node)
        if resolved is not None:
            if not self._chained(node):
                self._add(resolved.api, node, f"new {resolved.symbol}", "call")
        else:
            name = node_text(type_node).split("<")[0].rsplit(".", 1)[-1]
            self._record_http(node, name, node, constructor=True)
        self.visit(node.child_by_field_name("arguments"))
        for child in named(node):
            if child.type == "class_body":  # anonymous class
                self._in_scope("class", None, child)

    def _record_http(self, node: Node, name: str, call: Node, constructor: bool = False) -> None:
        """URI.create("https://api.stripe.com/..."), new HttpPost(url), WebClient .uri(url)."""
        method = (URL_TYPES if constructor else URL_METHODS).get(name)
        if method is None:
            return
        if name == "uri":  # webClient.post().uri(url)
            obj = call.child_by_field_name("object")
            if obj is not None and obj.type == "method_invocation":
                verb = node_text(obj.child_by_field_name("name"))
                if verb in ("get", "post", "put", "patch", "delete", "head", "options"):
                    method = verb.upper()
        args = named(call.child_by_field_name("arguments"))
        url = self._static_string(args[0]) if args else None
        provider = match_url(url) if url else None
        if provider is not None:
            self._add(api_for(provider, MAVEN), node, f"{method} {url.split('?')[0]}", "http")
