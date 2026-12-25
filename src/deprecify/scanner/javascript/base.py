"""Layer 1: scopes, name lookup, recording, and dispatch to `_visit_<node type>`.

Each layer only calls methods from the layers below it. `visit` is the one
exception: it finds handlers by name and records type declarations, so it
reaches into higher layers.
"""

from __future__ import annotations

from tree_sitter import Node

from deprecify.known_apis import KnownApi
from deprecify.models import CallSite
from deprecify.scanner.javascript.bindings import Binding, Scope
from deprecify.scanner.javascript.constants import BUILTIN_MEMBERS, TYPE_DECLARATIONS, TYPE_ONLY
from deprecify.scanner.javascript.syntax import named


class Base:
    def __init__(self, file: str, modules: dict | None = None) -> None:
        self.file, self.modules = file, modules or {}  # the project's modules' SDK exports
        self.scopes: list[Scope] = [Scope("module")]
        self.module = self.scopes[0]
        self.sites: list[tuple[KnownApi, CallSite]] = []
        self._deferred: list[tuple[Node, list[Scope]]] = []

    # ── entry point ──────────────────────────────────────────────────────────

    def run(self, root: Node) -> list[tuple[KnownApi, CallSite]]:
        self.visit(root)
        while self._deferred:  # function bodies, in the order they were defined
            body, stack = self._deferred.pop(0)
            self.scopes = stack
            self.visit(body)
        return sorted(self.sites, key=lambda pair: pair[1].line)

    @property
    def _scope(self) -> Scope:
        return self.scopes[-1]

    def _reference(self, api: KnownApi, node: Node, symbol: str) -> None:
        """Record a reference. `X.prototype` counts as `X`; `err.name` doesn't count."""
        symbol = symbol.removesuffix(".prototype")
        if symbol.rsplit(".", 1)[-1] not in BUILTIN_MEMBERS:
            self._add(api, node, symbol, "reference")

    def _add(self, api: KnownApi, node: Node, symbol: str, kind: str) -> None:
        self.sites.append((api, CallSite(self.file, node.start_point.row + 1, symbol, kind)))

    # ── name lookup ──────────────────────────────────────────────────────────

    def _find_scope(self, name: str) -> Scope | None:
        for scope in reversed(self.scopes):
            if scope.kind != "class" and name in scope.names:
                return scope
        return None

    def _lookup(self, name: str) -> Binding:
        scope = self._find_scope(name)
        return scope.names[name] if scope is not None else None

    def _this_attrs(self) -> dict[str, Binding] | None:
        """The class attribute table `this` refers to here, if any."""
        for scope in reversed(self.scopes):
            if scope.kind == "arrow":
                continue  # arrow functions keep the `this` of the code around them
            if scope.kind == "function":
                return scope.owner.attrs if scope.owner is not None else None
            if scope.kind == "class":  # class field initialisers
                return scope.attrs
            return None
        return None

    def visit(self, node: Node | None) -> None:
        if node is None or node.type in TYPE_ONLY:
            return
        if node.type in TYPE_DECLARATIONS:  # type Msg = OpenAI.Chat.ChatCompletionMessage
            self._record_types(node)
            return
        handler = getattr(self, f"_visit_{node.type}", None)
        if handler is not None:
            handler(node)
        else:
            for child in named(node):
                self.visit(child)
