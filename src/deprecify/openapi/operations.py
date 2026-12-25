"""Compare two OpenAPI documents operation by operation."""

from __future__ import annotations

import re

from deprecify.openapi.bodies import compare_request_body, compare_responses
from deprecify.openapi.model import LEVELS, Change, DiffReport
from deprecify.openapi.params import compare_parameters, parameters
from deprecify.openapi.refs import Resolver
from deprecify.openapi.rules import RULES
from deprecify.openapi.schemas import SchemaDiff
from deprecify.openapi.security import compare_schemes, compare_security
from deprecify.openapi.sunset import sunset_of

METHODS = ("get", "put", "post", "delete", "patch", "head", "options", "trace")
Operations = dict[str, tuple[str, dict, dict]]  # "GET /v1/x/{}" -> (path, path item, operation)


def operations(document: dict, resolver: Resolver) -> Operations:
    found: Operations = {}
    for path, item in (document.get("paths") or {}).items():
        item, _ = resolver.resolve(item)
        if not isinstance(item, dict):
            continue
        shape = re.sub(r"{[^}]+}", "{}", str(path))  # /v1/charges/{id} == /v1/charges/{charge}
        for method in METHODS:
            if isinstance(item.get(method), dict):
                found[f"{method.upper()} {shape}"] = (str(path), item, item[method])
    return found


def _change(rule: str, operation: str, **extra) -> Change:
    level, message = RULES[rule]
    return Change(level, rule, operation, "operation", message, **extra)


def _version(document: dict) -> str:
    return str((document.get("info") or {}).get("version", ""))


def diff_documents(old: dict, new: dict, old_source: str = "old", new_source: str = "new"):
    """A DiffReport of every change, breaking first."""
    old_refs, new_refs = Resolver(old), Resolver(new)
    before, after = operations(old, old_refs), operations(new, new_refs)
    out: list[Change] = []
    for key in sorted(before.keys() - after.keys()):
        path, _, op = before[key]
        rule = "deprecated-operation-removed" if op.get("deprecated") else "operation-removed"
        out.append(_change(rule, f"{key.split()[0]} {path}"))
    for key in sorted(after.keys() - before.keys()):
        out.append(_change("operation-added", f"{key.split()[0]} {after[key][0]}"))
    for key in sorted(before.keys() & after.keys()):
        (old_path, old_item, old_op), (new_path, new_item, new_op) = before[key], after[key]
        name = f"{key.split()[0]} {new_path}"
        if new_op.get("deprecated") is True and old_op.get("deprecated") is not True:
            out.append(_change("operation-deprecated", name, sunset=sunset_of(new_op, new_refs)))
        diff = SchemaDiff(old_refs, new_refs, name, out)
        compare_parameters(
            diff,
            parameters(old_path, old_item, old_op, old_refs),
            parameters(new_path, new_item, new_op, new_refs),
        )
        compare_request_body(diff, old_op, new_op)
        compare_responses(diff, old_op, new_op)
        compare_security(diff, old, new, old_op, new_op)
    compare_schemes(old, new, out)
    out.sort(key=lambda c: (LEVELS.index(c.level), c.operation, c.where, c.rule))
    return DiffReport(old_source, new_source, _version(old), _version(new), out)
