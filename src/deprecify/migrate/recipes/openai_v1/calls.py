"""openai.ChatCompletion.create(...) -> client.chat.completions.create(...).

1.x calls go through a client. One is made at the top of each file that needs it, from
the module settings 0.x used (openai.api_key and others). As in 0.x, a missing key fails
when a request is made, not on import, so tests that mock the calls run without one.
"""

from __future__ import annotations

import re

import libcst as cst

from deprecify.migrate.recipes.openai_v1 import names as n
from deprecify.migrate.recipes.openai_v1.arguments import (
    arguments,
    client_line,
    free_name,
    instructed,
    old_call,
    sets_client,
)
from deprecify.migrate.recipes.pytools import (
    add_imports,
    add_statements,
    dotted,
    expr,
    import_end,
    names,
)
from deprecify.migrate.recipes.pytools import module_alias as alias_of

# 0.x only missed the key when a call was made; a new client refuses to start without one.
KEY = 'os.environ.get("OPENAI_API_KEY", "none")'


class Calls(cst.CSTTransformer):
    METADATA_DEPENDENCIES = (cst.metadata.QualifiedNameProvider,)

    def __init__(self, context) -> None:
        super().__init__()
        self.context, self.used, self.depth, self.settings = context, set(), 0, {}

    def visit_Module(self, node: cst.Module) -> bool:
        self.azure = bool(re.search(r"\bapi_type\b|\bdeployment_id\b", node.code))
        if self.azure:
            self.context.note_line(1, n.AZURE_NOTE)
        taken = set(re.findall(r"\b\w+\b", node.code))
        self.names = {False: free_name("client", taken), True: free_name("async_client", taken)}
        self.context.state["clients"] = set(self.names.values())
        return not self.azure

    def visit_FunctionDef(self, node) -> None:
        self.depth += 1

    def leave_FunctionDef(self, original, updated):
        self.depth -= 1
        return updated

    def leave_Assign(self, original: cst.Assign, updated: cst.Assign):
        for target in original.targets:
            setting = (dotted(target.target) or "").rpartition(".")[2]
            if names(self, target.target) & {f"openai.{s}" for s in n.MODULE_SETTINGS}:
                if self.depth:
                    self.context.note(original, n.RUNTIME_NOTE.format(setting=setting))
                else:
                    self.settings[setting] = True
        return updated

    def leave_Call(self, original: cst.Call, updated: cst.Call):
        found = old_call(names(self, original.func))
        if found is None:
            return updated
        cls, method, is_async = found
        if cls in n.REMOVED or (cls, method) not in n.METHODS:
            self.context.note(original, f"openai.{cls} was removed in 1.0 with no counterpart")
            return updated
        args, options = arguments(updated.args, method)
        receiver = self.names[is_async]
        if options:
            receiver = f"{receiver}.with_options({', '.join(options)})"
        resource = n.RESOURCES[cls][0]
        call = updated.with_changes(func=expr(f"{receiver}.{resource}.{n.METHODS[cls, method]}"),
                                    args=args)  # fmt: skip
        self.used.add(is_async)
        return cst.Attribute(call, cst.Name("content")) if method == "download" else call

    def leave_Module(self, original: cst.Module, updated: cst.Module) -> cst.Module:
        if not self.used:
            return updated
        module = add_imports(updated, ["openai", "os"])
        openai = alias_of(module, "openai") or "openai"
        options = [f"api_key={openai}.api_key or {KEY}"]
        options += [f"{n.MODULE_SETTINGS[s]}={openai}.{s}" for s in ("organization", "api_base")
                    if s in self.settings]  # fmt: skip
        clients = {self.names[a]: f"{openai}.{'Async' * a}OpenAI" for a in sorted(self.used)}
        made = [client_line(name, cls, options) for name, cls in clients.items()]
        module, made = instructed(module, made, list(clients), self.context)
        settings = [i + 1 for i, s in enumerate(module.body) if sets_client(s, openai)]
        return add_statements(module, made, max([import_end(module), *settings]))
