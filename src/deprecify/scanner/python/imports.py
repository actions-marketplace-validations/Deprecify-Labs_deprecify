"""Layer 4: `import x`, `import x as y` and `from x import y`."""

from __future__ import annotations

import ast

from deprecify.known_apis import match_import
from deprecify.scanner.python.bind import Binder
from deprecify.scanner.python.bindings import Namespace, Scope, Sdk


class Importer(Binder):
    def _bind_import(self, node: ast.Import | ast.ImportFrom, scope: Scope, record: bool) -> None:
        if isinstance(node, ast.Import):
            for alias in node.names:
                self._bind_module(alias, node.lineno, scope, record)
        elif node.module is None or node.level:  # relative import: the project's own code
            for alias in node.names:
                if alias.name != "*":
                    scope.names[alias.asname or alias.name] = None
        else:
            self._bind_names(node, scope, record)

    def _bind_module(self, alias: ast.alias, line: int, scope: Scope, record: bool) -> None:
        """`import openai`, `import openai as ai` and `import google.genai`."""
        api, top = match_import(alias.name), alias.name.split(".")[0]
        if api is None:
            local = alias.asname or top
            if not isinstance(scope.names.get(local), Namespace):
                scope.names[local] = None
            return
        if record:
            self._add(api, line, f"import {alias.name}", "import")
        if alias.asname:
            scope.names[alias.asname] = Sdk(api, alias.name)
        elif match_import(top) is api:  # import stripe.checkout -> `stripe`
            scope.names[top] = Sdk(api, top)
        else:  # import google.genai -> only `google.genai.*` is the SDK
            namespace = scope.names.get(top)
            if not isinstance(namespace, Namespace):
                namespace = scope.names[top] = Namespace()
            namespace.modules[api.import_name] = api

    def _bind_names(self, node: ast.ImportFrom, scope: Scope, record: bool) -> None:
        """`from openai import OpenAI`, `from google import genai` and `from stripe import *`."""
        module_api = match_import(node.module)
        for alias in node.names:
            api, full = module_api, f"{node.module}.{alias.name}"
            if alias.name != "*":
                api = api or match_import(full)
                scope.names[alias.asname or alias.name] = Sdk(api, full) if api else None
            if api and record:
                self._add(api, node.lineno, f"from {node.module} import {alias.name}", "import")

    def visit_Import(self, node: ast.Import) -> None:
        self._bind_import(node, self._scope, record=True)

    def visit_ImportFrom(self, node: ast.ImportFrom) -> None:
        self._bind_import(node, self._scope, record=True)
