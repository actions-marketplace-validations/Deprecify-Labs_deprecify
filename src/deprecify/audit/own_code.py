"""Runs the checks on the project's own code while the scan reads it."""

from __future__ import annotations

import re
from pathlib import Path

from deprecify.audit.parts import part
from deprecify.audit.tracked import tracked
from deprecify.yourcode import java, javascript, keys, python, workflows
from deprecify.yourcode.files import having
from deprecify.yourcode.model import Hit

LOOK = {"Python": python.look, "JavaScript": javascript.look, "TypeScript": javascript.look,
        "Java": java.look}  # fmt: skip
LOOKED_AT = re.compile(r"\bnosec\b|\bnosemgrep\b")  # somebody read this line and says it's fine


class Checks:
    """Called with every source file while the scan reads it; `rest` looks at the other files."""

    def __init__(self) -> None:
        self.hits: list[Hit] = []
        self.lines: dict[str, int] = {}  # of each source file

    def __call__(self, text: str, file: str, language: str) -> None:
        self.lines[file] = text.count("\n") + 1
        if part(file) == "tests":  # a test does these things on purpose
            return
        try:
            found = list(LOOK[language](text, file))
        except (SyntaxError, ValueError, RecursionError):
            return  # the scan says which files it couldn't read
        lines = text.split("\n") if found else []
        self.hits += [Hit(h.rule, h.file, h.line, keys.mask(h.what)) for h in found
                      if not LOOKED_AT.search(lines[h.line - 1])]  # fmt: skip

    def rest(self, root: Path, skip: tuple[str, ...], owner: str) -> list[Hit]:
        """`owner`: who owns the project on GitHub, "" when that isn't known."""
        starts = [start for kind in keys.kinds().values() for start in kind.start]
        for file, text in having(root, tracked(root), starts, skip):
            tests = part(file) == "tests"
            for key in keys.find(text):
                if key.real and (key.sure or not tests):
                    line = text.count("\n", 0, key.begins) + 1
                    self.hits.append(Hit(f"secret-{key.kind.name}", file, line, key.shown))
        folder = root / ".github"
        for path in sorted(folder.rglob("*.y*ml")) if folder.is_dir() else ():
            file = path.relative_to(root).as_posix()
            if workflows.is_workflow(file):
                text = path.read_text(encoding="utf-8", errors="replace")
                self.hits += workflows.look(text, file, owner)
        return self.hits
