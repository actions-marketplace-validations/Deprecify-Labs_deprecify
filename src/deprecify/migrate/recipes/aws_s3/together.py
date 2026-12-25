"""Files that use each other move together, or stay together.

A file that makes its own client and keeps the SDK's types to itself can move alone. One that is
handed a client, hands one out, returns a list of buckets, or only catches the exceptions can't:
with the client still on 1.x elsewhere, a file that catches 2.x exceptions would compile and miss
every error.
"""

from __future__ import annotations

import re

from deprecify.migrate.model import Note

S3 = "com.amazonaws.services.s3"
MAKES = re.compile(r"\bAmazonS3ClientBuilder\b|\bnew\s+AmazonS3Client\s*\(")
IMPORTED = re.compile(r"^\s*import\s+com\.amazonaws\.[\w.]*?(\w+)\s*;", re.M)
METHOD = re.compile(r"(?:(?<=[;{}])|\A)([^;{}]*?)\b\w+\s*\(([^()]*)\)\s*(?:throws[\w\s,.]+)?\{")
OWN = re.compile(r"\bprivate\b|\b(?:catch|for|if|while|switch|synchronized|try|new)\s*$")
NOTE = "Not changed: {files} on 1.x, and this file works with what's there. Move them together"

Done = dict[str, tuple[str, str, list[Note]]]  # file -> before, after, notes


def _shares(text: str) -> bool:
    """Whether a method that other files can call takes or returns one of the SDK's types."""
    names = "|".join(map(re.escape, IMPORTED.findall(text)))
    ours = re.compile(rf"\b(?:{names})\b") if names else None
    for method in METHOD.finditer(text) if ours else ():
        before = method[1] + text[method.end(1) : method.start(2) - 1]
        if OWN.search(before.rstrip()):
            continue
        if ours.search(method[1]) or ours.search(method[2]):
            return True
    return False


def _alone(text: str) -> bool:
    return bool(MAKES.search(text)) and not _shares(text)


def settle(done: Done, recipe: str) -> Done:
    """`done`, without the changes that would leave a file on another version than its client."""
    stay = [file for file, (before, after, notes) in done.items() if before == after and notes]
    with_s3 = [file for file in stay if S3 in done[file][0]]
    out: Done = {}
    for file, (before, after, notes) in done.items():
        around = with_s3 if S3 in before else stay
        if before == after or not around or _alone(before):
            out[file] = (before, after, notes)
            continue
        more = f" and {len(around) - 1} more stay" if len(around) > 1 else " stays"
        said = NOTE.format(files=around[0] + more)
        out[file] = (before, before, [Note(file, 1, recipe, said)])
    return out
