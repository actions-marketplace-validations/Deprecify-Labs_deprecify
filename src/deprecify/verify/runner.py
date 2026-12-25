"""Install a copy of the project, then run its tests under coverage, in a sandbox."""

from __future__ import annotations

import shutil
from dataclasses import dataclass, field
from pathlib import Path

from deprecify import textfile
from deprecify.scanner.files import SKIP_DIRS
from deprecify.yourcode.keys import mask

OUT = ".deprecify"  # where the run leaves its reports, inside the copy
SECRETS = (".env", ".netrc", ".pypirc", "credentials.json")  # left out of the copy


@dataclass
class Run:
    outcomes: dict[str, str] = field(default_factory=dict)  # test id -> passed/failed/skipped
    executed: dict[str, set[int]] = field(default_factory=dict)  # file -> lines the tests ran
    measured: dict[str, set[int]] = field(
        default_factory=dict
    )  # file -> lines with code (JS, Java)
    said: str = ""  # the end of what the tests printed
    error: str | None = None  # why there are no results: the install or pytest itself failed

    def failed(self) -> set[str]:
        return {test for test, result in self.outcomes.items() if result == "failed"}


def _ignore(directory: str, names: list[str]) -> set[str]:
    return {
        name for name in names
        if name in SKIP_DIRS or name in {".git", OUT}
        or (name.startswith(SECRETS) and not name.endswith((".example", ".sample", ".template")))
    }  # fmt: skip


def copy(root: Path, to: Path, changes: dict[str, str]) -> Path:
    """A copy of `root` without version control, environments or secrets, with `changes`."""
    shutil.copytree(root, to, ignore=_ignore, symlinks=True)
    for file, text in changes.items():
        (to / file).parent.mkdir(parents=True, exist_ok=True)
        original = root / file  # its encoding and line endings: write_text would add \r
        textfile.write(to / file, text, like=original.read_bytes() if original.is_file() else b"")
    return to


def tail(text: str, lines: int = 25) -> str:
    """The end of what a command printed, with any key in it hidden."""
    return "\n".join(mask(text).strip().splitlines()[-lines:])


def run(tree: Path, tools, sandbox, timeout: int, prefix: str = "") -> Run:
    """Install the copy, then run its tests; `prefix` runs first (to start mock APIs)."""
    (tree / OUT).mkdir(exist_ok=True)
    tools.prepare(tree)
    done = sandbox.run(tree, tools.setup(), network=True, timeout=timeout, image=tools.image)
    if done.code != 0:
        return Run(error=f"installing the project failed:\n{tail(done.output)}")
    script = prefix + tools.test()
    done = sandbox.run(tree, script, network=False, timeout=timeout, image=tools.image)
    found = tools.read(tree) or Run(error=f"{tools.runner} didn't run:\n{tail(done.output)}")
    found.said = tail(done.output, 60)
    return found
