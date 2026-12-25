"""A clean copy to make a fix on: the last commit, so unsaved work is never part of it. In a
folder without Git it is the folder as it is now."""

from __future__ import annotations

import shutil
from dataclasses import dataclass, field
from pathlib import Path

from deprecify.fix.git import NO_LFS, GitError, git
from deprecify.verify.runner import OUT, SECRETS
from deprecify.verify.runner import copy as copy_folder


@dataclass
class Snapshot:
    tree: Path  # the copy
    top: Path | None = None  # the top folder of its Git repository
    commit: str = ""  # what it is a copy of; "" without Git
    branch: str = ""
    prefix: str = ""  # the folder's place in its repository, such as "services/shop/"
    unsaved: list[str] = field(default_factory=list)  # files with changes that aren't in it


def _unsaved(root: Path, prefix: str) -> list[str]:
    said = git(root, "status", "--porcelain", "--untracked-files=normal", "-z", "--", ".")
    paths = [entry[3:] for entry in said.split("\0") if len(entry) > 3 and entry[2] == " "]
    return [path.removeprefix(prefix) for path in paths]


def _check_out(root: Path, top: Path, tree: str, to: Path) -> None:
    """Git works at the top folder: below it, it would leave out what's beside that folder."""
    index = to.parent / f"{to.name}.index"
    to.mkdir(parents=True)
    git(top, "read-tree", tree, index=index)
    # Files that a sparse checkout leaves out may not even have been downloaded
    said = git(root, "ls-files", "-t", "-z", "--", ".").split("\0")
    left_out = "\0".join(line[2:] for line in said if line.startswith("S "))
    if left_out:
        git(top, "update-index", "--force-remove", "-z", "--stdin", index=index,
            stdin=left_out.encode())  # fmt: skip
    # --force: two names that differ only in case are one file on a Mac and on Windows
    git(top, *NO_LFS, "checkout-index", "--all", "--quiet", "--force",
        f"--prefix={to.as_posix()}/", index=index)  # fmt: skip
    index.unlink(missing_ok=True)


def take(root: Path, to: Path) -> Snapshot:
    """`root` as of its last commit, in the new folder `to`. Files with secrets that somebody
    committed are left out, as they are from every test run."""
    try:
        commit = git(root, "rev-parse", "--verify", "HEAD^{commit}")
        prefix = git(root, "rev-parse", "--show-prefix")
        top = Path(git(root, "rev-parse", "--show-toplevel"))
    except GitError:  # no Git, no repository, or no commit yet
        return Snapshot(copy_folder(root, to, {}))
    _check_out(root, top, f"{commit}:{prefix}" if prefix else commit, to)
    for path in [p for p in to.rglob("*") if p.name.startswith(SECRETS) or p.name == OUT]:
        if path.name.endswith((".example", ".sample", ".template")):
            continue
        shutil.rmtree(path) if path.is_dir() and not path.is_symlink() else path.unlink()
    try:
        branch = git(root, "symbolic-ref", "--short", "-q", "HEAD")
    except GitError:
        branch = ""  # not on a branch
    return Snapshot(to, top, commit, branch, prefix, _unsaved(root, prefix))
