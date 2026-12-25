"""GitHub workflows: text from anybody that is run as a command, and actions that can change.
They're read line by line, which is enough for the two keys that matter: `uses` and `run`."""

from __future__ import annotations

import re
from collections.abc import Iterator

import yaml

from deprecify.yourcode.model import Hit

USES = re.compile(r"^\s*(?:-\s+)?uses:\s*['\"]?([\w.-]+)/([\w./-]+)@([\w./-]+)")
COMMIT = re.compile(r"[0-9a-f]{40}")
BRANCHES = {"main", "master", "dev", "develop", "trunk", "latest", "next", "canary", "nightly"}
GITHUB = {"actions", "github"}  # made by GitHub, which runs the workflow as well
STARTS = re.compile(r"^(\s*)((?:-\s+)?)(?:run|script):\s*(.*)$")
ANYBODY = re.compile(
    r"\$\{\{\s*(?:github\.head_ref|github\.event\.(?:(?:issue|pull_request|discussion)\.(?:title|body)"
    r"|(?:comment|review|review_comment)\.body|pull_request\.head\.(?:ref|label)"
    r"|workflow_run\.head_branch|workflow_run\.head_commit\.message))\s*(?:\|\|[^}]*)?\}\}"
)
# What starts a workflow with this project's own rights and keys, though anybody can cause it, and
# the text that comes with it. One started by `pull_request` or by a review has neither the rights
# nor the keys when the pull request comes from outside.
OPEN = {
    "issues": "issue.", "issue_comment": "issue.|comment.", "discussion": "discussion.",
    "discussion_comment": "discussion.|comment.", "workflow_run": "workflow_run.",
    "pull_request_target": "pull_request.|head_ref",
}  # fmt: skip


def is_workflow(file: str) -> bool:
    return bool(re.search(r"(^|/)\.github/(workflows/[^/]+|actions/.+/action)\.ya?ml$", file))


def _runs(lines: list[str]) -> Iterator[tuple[int, str]]:
    """(line, text) of every line that is run as a command or a script."""
    deep = -1  # how far in the `run:` stands that we're inside
    for number, text in enumerate(lines, 1):
        if deep >= 0 and text.strip() and len(text) - len(text.lstrip()) <= deep:
            deep = -1
        if found := STARTS.match(text):
            deep = len(found[1]) + len(found[2])
        if deep >= 0:
            yield number, text


def _open(text: str) -> tuple[str, ...]:
    """The text that anybody can send to this workflow, as the names of it start."""
    try:
        read = yaml.safe_load(text)
    except (yaml.YAMLError, ValueError, RecursionError):
        return ()
    starts = read.get("on", read.get(True)) if isinstance(read, dict) else None  # YAML 1.1: true
    names = [starts] if isinstance(starts, str) else list(starts or ())
    return tuple(name for start in names for name in OPEN.get(start, "").split("|") if name)


def _name(expression: str) -> str:
    """ "issue.title" in "${{ github.event.issue.title }}"."""
    return re.sub(r"^\$\{\{\s*github\.(event\.)?", "", expression)


def look(text: str, file: str, owner: str) -> Iterator[Hit]:
    """`owner`: who owns this project on GitHub. Their own actions are theirs to change."""
    lines = text.splitlines()
    for number, line in enumerate(lines, 1):
        found = USES.match(line)
        if not found or found[1] in GITHUB or found[1].lower() == owner.lower():
            continue
        if not COMMIT.fullmatch(found[3]):
            rule = "action-branch" if found[3] in BRANCHES else "action-tag"
            yield Hit(rule, file, number, f"{found[1]}/{found[2]}@{found[3]}")
    told = [(number, found) for number, line in _runs(lines) if (found := ANYBODY.search(line))]
    if not told or "author_association" in text:  # it asks who wrote it
        return
    sent = _open(text)
    for number, found in told:
        if _name(found[0]).startswith(sent):
            yield Hit("workflow-run", file, number, found[0])
