"""Layer 2: the entry point, imports, and classes from SDK wildcard imports."""

from __future__ import annotations

from tree_sitter import Node

from deprecify.known_apis import KnownApi
from deprecify.models import CallSite
from deprecify.scanner.java.base import Base
from deprecify.scanner.java.bindings import Sdk
from deprecify.scanner.java.constants import CLASS_LIKE
from deprecify.scanner.java.jdk import JDK_CLASSES, SAFE_JDK_WILDCARDS
from deprecify.scanner.java.syntax import named, node_text


def _own_names(root: Node) -> set[str]:
    """The file's own classes and type parameters: no wildcard import supplies these."""
    names: set[str] = set()
    stack = [root]
    while stack:
        node = stack.pop()
        name = node.child_by_field_name("name") if node.type in CLASS_LIKE else None
        if node.type == "type_parameter":
            kinds = ("type_identifier", "identifier")
            name = next((c for c in node.named_children if c.type in kinds), None)
        if name is not None:
            names.add(node_text(name))
        stack.extend(node.named_children)
    return names


class Importer(Base):
    def run(self, root: Node) -> list[tuple[KnownApi, CallSite]]:
        for child in named(root):  # imports first: they apply to the whole file
            if child.type == "import_declaration":
                self._import(child)
        if not self.wildcards:
            self._own_package(root)
        self.type_parameters = _own_names(root) if self.wildcards else set()
        self.visit(root)
        return sorted(self.sites, key=lambda pair: pair[1].line)

    def _own_package(self, root: Node) -> None:
        """A file in an SDK's own package, as Azure's samples in com.azure..., uses its classes
        without importing them."""
        package = next((c for c in named(root) if c.type == "package_declaration"), None)
        name = next((node_text(c) for c in named(package) if "identifier" in c.type), "")
        api = self._match(name) if name else None
        if api is not None:
            self.wildcards.append((api, name))

    def _wildcard(self, name: str) -> Sdk | None:
        """A class name brought in by the file's one SDK wildcard import, when unambiguous.

        With `import com.stripe.model.*;`, `Charge` is `com.stripe.model.Charge` unless
        the name is imported explicitly, declared in the repository, a JDK class, a type
        parameter, or the file has other wildcard imports that could supply it.
        """
        if (
            len(self.wildcards) != 1
            or self.ambiguous
            or len(name) < 3
            or not name[0].isupper()
            or name.isupper()
            or name in JDK_CLASSES
            or name in self.imported
            or name in self.own_types
            or name in self.type_parameters
        ):
            return None
        api, package = self.wildcards[0]
        return Sdk(api, f"{package}.{name}")

    def _import(self, node: Node) -> None:
        name_node = next((c for c in named(node) if c.type != "asterisk"), None)
        name = node_text(name_node)
        is_static = any(c.type == "static" for c in node.children)
        wildcard = any(c.type == "asterisk" for c in node.children)
        api = self._match(name)
        if not wildcard:
            self.imported.add(name.rsplit(".", 1)[-1])
        elif api is not None and not is_static:
            self.wildcards.append((api, name))
        elif api is None and name not in SAFE_JDK_WILDCARDS:
            self.ambiguous = True  # e.g. java.security.* could supply any unknown name
        if api is None:
            return
        label = f"import {'static ' if is_static else ''}{name}{'.*' if wildcard else ''}"
        self._add(api, node, label, "import")
        if wildcard:
            return
        simple = name.rsplit(".", 1)[-1]
        (self.static_imports if is_static else self.types)[simple] = Sdk(api, name)
