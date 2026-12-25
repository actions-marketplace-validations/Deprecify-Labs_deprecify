"""Layer 6: `import` and `export ... from` statements."""

from __future__ import annotations

from tree_sitter import Node

from deprecify.known_apis import match_npm_import
from deprecify.scanner.javascript.bind import Binder
from deprecify.scanner.javascript.bindings import Sdk, member_of
from deprecify.scanner.javascript.modules import target
from deprecify.scanner.javascript.syntax import named, node_text, string_value


class Importer(Binder):
    def _visit_import_statement(self, node: Node) -> None:
        clause = next((c for c in named(node) if c.type.startswith("import_")), None)
        required = clause is not None and clause.type == "import_require_clause"
        specifier = string_value((clause if required else node).child_by_field_name("source"))
        api = match_npm_import(specifier) if specifier else None
        if api is not None:
            self._add(api, node, f'import "{specifier}"', "import")
        if clause is None:
            return
        own = target(self.file, specifier, self.modules) if specifier and api is None else None
        if own is not None:  # import { client } from "./openai"
            self._import_own(clause, own)
        else:
            self._import_names(clause, Sdk(api, specifier) if api is not None else None)

    def _import_names(self, clause: Node, root: Sdk | None) -> None:
        for child in named(clause):
            if child.type == "identifier":  # default import, or `import X = require(...)`
                self._scope.names[node_text(child)] = root
            elif child.type == "namespace_import":
                for name in named(child):
                    self._scope.names[node_text(name)] = root
            elif child.type == "named_imports":
                for spec in named(child):
                    name = node_text(spec.child_by_field_name("name"))
                    alias = spec.child_by_field_name("alias")
                    self._scope.names[node_text(alias) or name] = member_of(root, name)

    def _import_own(self, clause: Node, exports: dict) -> None:
        for child in named(clause):
            if child.type == "identifier":
                self._scope.names[node_text(child)] = exports.get("default") or exports.get("=")
            for spec in named(child) if child.type == "named_imports" else ():
                name, alias = spec.child_by_field_name("name"), spec.child_by_field_name("alias")
                self._scope.names[node_text(alias or name)] = exports.get(node_text(name))

    def _visit_export_statement(self, node: Node) -> None:
        specifier = string_value(node.child_by_field_name("source"))
        if specifier is not None:  # export { x } from "openai"
            api = match_npm_import(specifier)
            if api is not None:
                self._add(api, node, f'export from "{specifier}"', "import")
            return
        for child in named(node):
            self.visit(child)
