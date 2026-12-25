"""What is known about one version of a package, and about all of them."""

from __future__ import annotations

from dataclasses import dataclass, field

from deprecify.packages.model import Package


@dataclass(frozen=True)
class About:
    licence: str = ""  # its SPDX name, or "" when the package doesn't say one we can read
    requires: tuple[str, ...] = ()  # the packages it needs
    optional: tuple[str, ...] = ()  # the ones it works with when they are there


@dataclass
class Facts:
    about: dict[tuple[str, str, str], About] = field(default_factory=dict)  # with the version
    newest: dict[tuple[str, str], str] = field(default_factory=dict)
    missing: set[tuple[str, str, str]] = field(default_factory=set)  # the registry has none
    note: str = ""  # what couldn't be asked

    def of(self, package: Package) -> About | None:
        """None: nobody could say, which is not the same as a package that names no licence."""
        return self.about.get((*package.key, package.version))
