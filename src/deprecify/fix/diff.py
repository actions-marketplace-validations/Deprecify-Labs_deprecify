"""A changed file as the page draws it: lines with their old and new numbers, and gaps."""

from __future__ import annotations

import difflib
from pathlib import Path

from deprecify.fix.upgrade.locks import ECOSYSTEM
from deprecify.migrate import FileChange
from deprecify.scanner.files import language_of
from deprecify.scanner.manifests import is_manifest
from deprecify.yourcode.keys import mask

CONTEXT, MAX_LINE = 3, 400
MOST = 600  # lines shown for one file; a lockfile can change thousands


def rows(change: FileChange) -> dict:
    """{"file", "added", "removed", "lock", "blocks": [[[old, new, text], ...], ...], "more"}.
    A line that was taken out has no new number, and one that was added has no old one."""
    old, new = mask(change.before).splitlines(), mask(change.after).splitlines()
    blocks, added, removed, shown, name = [], 0, 0, 0, Path(change.file)
    # Around a line of a settings file there can be keys: those lines stay off the page
    plain = language_of(name.name) or is_manifest(name) or name.name in ECOSYSTEM
    matcher = difflib.SequenceMatcher(None, old, new, autojunk=len(old) > 5000)
    for group in matcher.get_grouped_opcodes(CONTEXT if plain else 0):
        block = []
        for tag, a, b, c, d in group:
            if tag == "equal":
                block += [[a + n + 1, c + n + 1, old[a + n]] for n in range(b - a)]
                continue
            block += [[n + 1, None, old[n]] for n in range(a, b)]
            block += [[None, n + 1, new[n]] for n in range(c, d)]
            added, removed = added + d - c, removed + b - a
        if shown < MOST:
            kept = block[: MOST - shown]
            blocks.append([[a, b, text[:MAX_LINE]] for a, b, text in kept])
        shown += len(block)
    return {
        "file": change.file, "added": added, "removed": removed, "blocks": blocks,
        "lock": name.name in ECOSYSTEM, "more": max(0, shown - MOST),
    }  # fmt: skip
