"""The next release's version, for .github/workflows/release.yml. Prints nothing when there is
nothing to release.

    python tools/release.py --message "$(git log -1 --format=%B)" [--bump patch|minor|major]

From the newest vX.Y.Z tag: a patch release by default, `[minor]` or `[major]` in the merge
commit's message (a squash merge's message is the pull request's title) for more, and
`[skip release]` for none. A merge that changes nothing in the package (only the website,
docs or benchmarks) isn't released either; `--bump` on a manual run releases regardless.
"""

from __future__ import annotations

import argparse
import re
import subprocess
import sys

TAG = re.compile(r"^v(\d+)\.(\d+)\.(\d+)$")
# What goes into the package on PyPI, or into the GitHub Action that a release tag pins.
SHIPPED = ("src/", "pyproject.toml", "hatch_build.py", "README.md", "LICENSE", "NOTICE",
           "action.yml", "action/")  # fmt: skip


def bump(tag: str, part: str) -> str:
    match = TAG.match(tag)
    if not match:
        raise ValueError(f"{tag!r} is not a vX.Y.Z tag")
    major, minor, patch = (int(n) for n in match.groups())
    if part == "major":
        return f"{major + 1}.0.0"
    if part == "minor":
        return f"{major}.{minor + 1}.0"
    return f"{major}.{minor}.{patch + 1}"


def part_from(message: str) -> str | None:
    """None when the message asks for no release."""
    text = message.lower()
    if "[skip release]" in text:
        return None
    if "[major]" in text:
        return "major"
    return "minor" if "[minor]" in text else "patch"


def shipped(paths: list[str]) -> bool:
    return any(path == item or path.startswith(item) for path in paths for item in SHIPPED)


def plan(tag: str, message: str, changed: list[str], forced: str | None = None) -> str | None:
    """The version to release, or None."""
    if forced:
        return bump(tag, forced)
    part = part_from(message)
    if part is None or not shipped(changed):
        return None
    return bump(tag, part)


def _git(*args: str) -> str:
    return subprocess.run(
        ["git", *args],
        check=True,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    ).stdout


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--message", default="")
    parser.add_argument("--bump", choices=["patch", "minor", "major"])
    args = parser.parse_args()
    tags = [t for t in _git("tag", "--merged", "HEAD", "--sort=-v:refname").split() if TAG.match(t)]
    if not tags:
        print("no vX.Y.Z tag to release from", file=sys.stderr)
        return 1
    changed = _git("diff", "--name-only", f"{tags[0]}..HEAD").split()
    version = plan(tags[0], args.message, changed, args.bump)
    print(version or "")
    print(f"from {tags[0]}: {version or 'nothing to release'}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
