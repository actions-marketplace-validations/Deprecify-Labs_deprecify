"""The repository's name, branch, commit and address, read from the files in .git. Git isn't
run: a scan must work without it, and a cloned repository's settings can make git run things."""

from __future__ import annotations

import configparser
import re
from pathlib import Path

_SSH = re.compile(r"^(?:ssh://)?git@([\w.-]+)[:/](.+?)(?:\.git)?/?$")
_WEB = re.compile(r"^https://(?:[^@/]+@)?([\w.-]+)/(.+?)(?:\.git)?/?$")


def _read(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8", errors="replace").strip()
    except OSError:
        return ""


def git_folder(root: Path) -> Path | None:
    """The .git folder of `root` or of a folder above it; in a worktree, the one it names."""
    for folder in (root, *root.parents):
        found = folder / ".git"
        if found.is_dir():
            return found
        named = _read(found).removeprefix("gitdir: ") if found.is_file() else ""
        if named:
            return (folder / named).resolve()
    return None


def _commit(git: Path, common: Path, ref: str) -> str:
    direct = _read(git / ref) or _read(common / ref)
    if direct:
        return direct
    packed = re.search(rf"^([0-9a-f]{{40}}) {re.escape(ref)}$", _read(common / "packed-refs"), re.M)
    return packed.group(1) if packed else ""


def web_address(remote: str) -> str:
    """https://github.com/owner/name for any way of writing it, without a name or a key."""
    found = _WEB.match(remote) or _SSH.match(remote)
    return f"https://{found.group(1)}/{found.group(2)}" if found else ""


def _remote(common: Path) -> str:
    parser = configparser.ConfigParser(strict=False, interpolation=None)
    try:
        parser.read_string(re.sub(r"^\s+", "", _read(common / "config"), flags=re.M))
        return parser.get('remote "origin"', "url", fallback="")
    except configparser.Error:
        return ""


def describe(root: Path) -> dict:
    """{"name", "branch", "commit", "url"}; empty strings for what isn't known."""
    about = {"name": root.name or "This folder", "branch": "", "commit": "", "url": ""}
    git = git_folder(root)
    if git is None:
        return about
    shared = _read(git / "commondir")  # a worktree keeps its own HEAD and shares the rest
    common = (git / shared).resolve() if shared else git
    head = _read(git / "HEAD")
    if head.startswith("ref: "):
        ref = head.removeprefix("ref: ")
        about |= {"branch": ref.removeprefix("refs/heads/"), "commit": _commit(git, common, ref)}
    else:
        about["commit"] = head
    if url := web_address(_remote(common)):  # its folder can have any name, such as /repo
        about |= {"url": url, "name": url.rpartition("/")[2]}
    return about
