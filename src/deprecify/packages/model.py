"""A package in a lockfile or manifest, and the inventory of all of them."""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field

from deprecify.advisories.data import normal


@dataclass
class Package:
    ecosystem: str  # "pypi", "npm" or "maven"
    name: str
    version: str  # "" when no file says which one is used
    file: str  # the lockfile or manifest it was read from
    id: str = ""  # its place in that file: `requires` names other packages by it
    requires: list[str] = field(default_factory=list)
    dev: bool = False  # only for development, as far as the file says
    public: bool = True  # False: from another registry, git or a web address
    licence: str = ""  # when the file says it
    asked: str = ""  # what a manifest asks for, such as ">=2.0"
    direct: bool = False  # a manifest of this repository names it

    @property
    def key(self) -> tuple[str, str]:
        return self.ecosystem, normal(self.ecosystem, self.name)


@dataclass
class Inventory:
    packages: list[Package] = field(default_factory=list)
    # The top of each lockfile's tree: file -> the ids that the project itself asks for
    roots: dict[str, list[str]] = field(default_factory=dict)
    own: set[tuple[str, str]] = field(default_factory=set)  # the repository's own packages
    asked: dict[tuple[str, str], list[tuple[str, str]]] = field(default_factory=dict)
    # ^ what manifests ask for: (registry, name) -> [(file, ">=2.0"), ...]
    errors: list[str] = field(default_factory=list)

    def by_name(self) -> dict[tuple[str, str], list[Package]]:
        """Every copy of each package, as a repository can hold several versions of one."""
        found = defaultdict(list)
        for package in self.packages:
            found[package.key].append(package)
        return dict(sorted(found.items()))


@dataclass
class Lock:
    """What one lockfile says."""

    packages: list[Package] = field(default_factory=list)
    roots: list[str] = field(default_factory=list)
    own: list[str] = field(default_factory=list)  # names of the project's own packages
