"""The project's own methods that return an SDK object, so `Clients.s3().deleteObject(...)`,
`new Clients().s3()...`, `this.s3()...` and an unqualified `s3()...` resolve.

A method's return type is read with its own file's imports. A class is found by its import
or in the same package, which covers same-package classes behind a wildcard import too.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from tree_sitter import Node, Parser

from deprecify.known_apis import match_java
from deprecify.scanner.java.syntax import java_files, named, node_text


@dataclass
class Methods:
    returns: dict[str, dict[str, str]] = field(default_factory=dict)  # class -> method -> type
    files: dict[str, tuple[str, list[str]]] = field(
        default_factory=dict
    )  # file -> package, classes


def _imports(root: Node) -> dict[str, str]:
    found = {}
    for node in named(root):
        if node.type == "import_declaration" and not any(
            c.type == "asterisk" for c in node.children
        ):
            name = node_text(next((c for c in named(node) if "identifier" in c.type), None))
            found[name.rsplit(".", 1)[-1]] = name
    return found


def _classes(root: Node, package: str, imports: dict[str, str], methods: Methods) -> list[str]:
    declared = []
    stack = [root]
    while stack:
        node = stack.pop()
        stack.extend(named(node))
        if node.type not in ("class_declaration", "interface_declaration", "enum_declaration"):
            continue
        full = ".".join(p for p in (package, node_text(node.child_by_field_name("name"))) if p)
        declared.append(full)
        for member in named(node.child_by_field_name("body")):
            kind = (
                member.child_by_field_name("type") if member.type == "method_declaration" else None
            )
            simple = node_text(kind).split("<")[0] if kind is not None else ""
            full_type = imports.get(simple, simple)
            if simple and match_java(full_type) is not None:
                name = node_text(member.child_by_field_name("name"))
                methods.returns.setdefault(full, {})[name] = full_type
    return declared


def project_methods(sources: list[Path], root: Path, java) -> Methods:
    methods = Methods()
    for path, text in java_files(sources):
        tree = Parser(java).parse(text.encode("utf-8"))
        package = next((node_text(named(n)[0]) for n in named(tree.root_node)
                        if n.type == "package_declaration" and named(n)), "")  # fmt: skip
        declared = _classes(tree.root_node, package, _imports(tree.root_node), methods)
        methods.files[path.relative_to(root).as_posix()] = (package, declared)
    return methods


def own_return(visitor, obj: Node | None, name: str) -> str | None:
    """The SDK type a call to one of the project's own methods returns, or None."""
    methods: Methods = visitor.methods
    if not methods.returns:
        return None
    package, here = methods.files.get(visitor.file, ("", []))
    if obj is None or obj.type == "this":  # s3() or this.s3(): this file's classes
        return next(
            (methods.returns[c][name] for c in here if name in methods.returns.get(c, {})), None
        )
    target = obj.child_by_field_name("type") if obj.type == "object_creation_expression" else obj
    if target is None or target.type not in ("identifier", "type_identifier"):
        return None
    simple = node_text(target)
    if visitor._lookup(simple)[0]:  # a variable, not a class
        return None
    imported = [
        c for c in methods.returns if c.endswith("." + simple) and simple in visitor.imported
    ]
    full = imported[0] if len(imported) == 1 else ".".join(p for p in (package, simple) if p)
    return methods.returns.get(full, {}).get(name)
