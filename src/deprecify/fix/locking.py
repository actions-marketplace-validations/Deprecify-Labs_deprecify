"""Bring the lockfiles in line with a change, with each project's own package manager."""

from __future__ import annotations

import shutil
from collections.abc import Callable
from pathlib import Path
from shlex import quote

from deprecify import textfile
from deprecify.fix.make import Made
from deprecify.fix.upgrade.locks import Lock, forget, lock
from deprecify.migrate import FileChange
from deprecify.verify.runner import OUT, tail

TIMEOUT = 600
LOCK = "lockfile"  # named beside the recipes, as what changed the file


def update(made: Made, sandbox, work: Path, say: Callable[[str], None]) -> None:
    """Adds the changed lockfiles to `made`. Without a sandbox, or when a tool can't do it,
    a person gets the command to run instead."""
    if not made.locks:
        return
    original, tree = Path(made.report.root), work / "locks"
    shutil.copytree(original, tree, symlinks=True)
    for change in made.report.changes:
        like = (original / change.file).read_bytes()
        textfile.write(tree / change.file, change.after, like=like)
    for file in made.locks:
        plan = lock(tree, file, made.steps)
        if sandbox is not None and plan.image:
            say(f"Updating {file} in a container")
            if _run(made, sandbox, original, tree, plan):
                continue
        made.hand.append({"file": file, "command": plan.hand})
    made.report.changes.sort(key=lambda change: change.file in made.locks)
    shutil.rmtree(tree, ignore_errors=True)


def _own(tree: Path, path: Path) -> bool:
    """A real file inside the copy. What runs in the container can put a link in its place, to a
    file of this computer, and reading that would put it in the change."""
    return (
        path.is_file() and not path.is_symlink() and path.resolve().is_relative_to(tree.resolve())
    )


def _run(made: Made, sandbox, original: Path, tree: Path, plan: Lock) -> bool:
    path, folder = tree / plan.file, (tree / plan.file).parent
    if not _own(tree, path):
        return False
    if path.name == "yarn.lock":
        path.write_text(forget(textfile.read(path), made.steps), encoding="utf-8")
    done = sandbox.run(tree, f"cd {_quoted(folder, tree)} && {plan.script}", network=True,
                       timeout=TIMEOUT, image=plan.image)  # fmt: skip
    shutil.rmtree(tree / OUT, ignore_errors=True)
    if done.code != 0 or not _own(tree, path):
        made.locked_out[plan.file] = tail(done.output, 12)
        return False
    before, now = textfile.read(original / plan.file), textfile.read(path)
    if now != before:
        made.report.changes.append(FileChange(plan.file, before, now, [LOCK]))
    return True


def _quoted(folder: Path, tree: Path) -> str:
    return quote(folder.relative_to(tree).as_posix())
