"""Git, run so that it changes nothing by surprise: no hooks, no file watcher, no questions,
and never the user's own index or files."""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

SAFE = ("-c", "core.fsmonitor=false", "-c", f"core.hooksPath={os.devnull}")
# A file kept in Git LFS stays its small pointer in a copy: nothing is downloaded
NO_LFS = ("-c", "filter.lfs.smudge=cat", "-c", "filter.lfs.process=",
          "-c", "filter.lfs.required=false")  # fmt: skip
# Set by a hook or a script that calls Deprecify: they would point git somewhere else
ELSEWHERE = {"GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_OBJECT_DIRECTORY", "GIT_PREFIX",
             "GIT_ALTERNATE_OBJECT_DIRECTORIES", "GIT_NAMESPACE", "GIT_COMMON_DIR"}  # fmt: skip


class GitError(Exception):
    """What git said, in its own words."""


def _name(args: tuple[str, ...]) -> str:
    """The command's own name: `-c setting` pairs come before it."""
    at = 0
    while args[at] == "-c":
        at += 2
    return args[at]


def git(root: Path, *args: str, index: Path | None = None, stdin: bytes | None = None) -> str:
    env = {name: value for name, value in os.environ.items() if name not in ELSEWHERE}
    env |= {
        "GIT_TERMINAL_PROMPT": "0",
        "GIT_OPTIONAL_LOCKS": "0",
        "LC_ALL": "C",
        "GIT_NO_LAZY_FETCH": "1",
    }  # nothing is downloaded, in a partial clone either
    if index is not None:
        env["GIT_INDEX_FILE"] = str(index)
    try:
        done = subprocess.run(["git", *SAFE, *args], cwd=root, env=env, input=stdin,
                              capture_output=True, timeout=120)  # fmt: skip
    except FileNotFoundError as exc:
        raise GitError("Git isn't installed") from exc
    except subprocess.TimeoutExpired as exc:
        raise GitError(f"git {_name(args)} took too long") from exc
    if done.returncode != 0:
        said = done.stderr.decode("utf-8", errors="replace").strip()
        raise GitError(said.removeprefix("fatal: ") or f"git {_name(args)} failed")
    return done.stdout.decode("utf-8", errors="replace").strip("\n")
