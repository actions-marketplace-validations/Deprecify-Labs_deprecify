"""What brings a package in: the way to it from the project itself, through a lockfile's tree."""

from __future__ import annotations

from collections import defaultdict, deque

from deprecify.packages.model import Inventory, Package


class Paths:
    def __init__(self, inventory: Inventory) -> None:
        self._at = {(p.file, p.id): p for p in inventory.packages if p.id}
        self._above: dict[tuple[str, str], list[str]] = defaultdict(list)
        for package in inventory.packages:
            for need in package.requires:
                self._above[package.file, need].append(package.id)
        self._roots = {(file, id) for file, ids in inventory.roots.items() for id in ids}

    def _top(self, file: str, id: str) -> bool:
        """The project asks for it: the lockfile says so, or a manifest names it."""
        return (file, id) in self._roots or self._at[file, id].direct

    def to(self, package: Package) -> list[Package]:
        """The shortest way: [what the project asks for, ..., the package]. Only the package
        when the project asks for it itself, or the file doesn't say what brings it in."""
        file, start = package.file, package.id
        if not start or self._top(file, start):
            return [package]
        came, todo = {start: ""}, deque([start])
        while todo:
            id = todo.popleft()
            if id != start and self._top(file, id):
                way = [id]
                while way[-1] != start:
                    way.append(came[way[-1]])
                return [self._at[file, step] for step in way]
            for above in self._above[file, id]:
                if above not in came and (file, above) in self._at:
                    came[above] = id
                    todo.append(above)
        return [package]
