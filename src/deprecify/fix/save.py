"""Save a fix as a new branch, or as a patch.

The branch is built inside Git's own store with an index of its own. The files in the folder, the
branch that is checked out, and what is staged stay exactly as they are, so unsaved work can't be
lost or end up in the commit.
"""

from __future__ import annotations

import difflib
import re
import tempfile
from pathlib import Path

from deprecify import textfile
from deprecify.fix.git import GitError, git
from deprecify.fix.snapshot import Snapshot
from deprecify.migrate import FileChange
from deprecify.yourcode.keys import mask


def branch_name(root: Path, wanted: str) -> str:
    """`wanted` as a name Git accepts, with a number when it exists already."""
    words = re.sub(r"[^a-z0-9]+", "-", wanted.lower()).strip("-") or "changes"
    if len(words) > 50:  # at the end of a word
        words = words[:51].rpartition("-")[0] or words[:50]
    taken = set(git(root, "for-each-ref", "--format=%(refname:short)", "refs/heads").splitlines())
    name = plain = f"deprecify/{words}"
    count = 2
    while name in taken:
        name, count = f"{plain}-{count}", count + 1
    return name


def _mode(root: Path, commit: str, path: str) -> str:
    """Its mode in the last commit, so a script stays one that can be run."""
    said = git(root, "ls-tree", "--full-tree", commit, "--", path)
    return said.split(" ", 1)[0] if said else "100644"


def to_branch(at: Snapshot, changes: list[FileChange], message: str, name: str) -> str:
    """Commit `changes` on top of `at.commit` as the new branch `name`. Returns the commit."""
    if at.top is None:  # --missing-ok below: a partial clone doesn't hold every file
        raise GitError("This folder has no Git commit to start a branch from")
    git(at.top, "check-ref-format", "--branch", name)
    with tempfile.TemporaryDirectory(prefix="deprecify-") as temp:
        index = Path(temp) / "index"
        git(at.top, "read-tree", at.commit, index=index)
        for change in changes:
            path, like = at.prefix + change.file, (at.tree / change.file).read_bytes()
            body = textfile.encode(change.after, like=like)
            blob = git(at.top, "hash-object", "-w", f"--path={path}", "--stdin", stdin=body)
            mode = _mode(at.top, at.commit, path)
            if mode == "120000":
                raise GitError(f"{path} is a link to another file. Change that file instead.")
            entry = f"{mode},{blob},{path}"
            git(at.top, "update-index", "--add", "--cacheinfo", entry, index=index)
        tree = git(at.top, "write-tree", "--missing-ok", index=index)
    commit = git(at.top, "commit-tree", tree, "-p", at.commit, "-F", "-", stdin=message.encode())
    git(at.top, "update-ref", f"refs/heads/{name}", commit, "")  # "": it mustn't exist yet
    return commit


def _lines(text: str) -> list[str]:
    """Split at line feeds only, as Git does."""
    return re.findall(r"[^\n]*\n|[^\n]+", text)


def patch(changes: list[FileChange]) -> str:
    """The changes as one file for `git apply`, which works without Git's history too."""
    lines: list[str] = []
    for change in changes:
        old, new = f"a/{change.file}", f"b/{change.file}"
        lines.append(f"diff --git {old} {new}\n")
        for line in difflib.unified_diff(_lines(change.before), _lines(change.after), old, new):
            lines.append(line if line.endswith("\n") else f"{line}\n\\ No newline at end of file\n")
    text = "".join(lines)
    if mask(text) != text:
        raise ValueError("A secret key stands beside the change, so it can't go in a patch.")
    return text
