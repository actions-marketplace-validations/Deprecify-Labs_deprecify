"""package.json, and the Node.js version a JavaScript project runs on."""

from __future__ import annotations

import json
import re
from pathlib import Path

NODES = (20, 22, 24)  # node:<n>-bookworm-slim images
DEFAULT = 22


def package(root: Path) -> dict:
    """package.json, or {} when there is none that can be read."""
    try:
        data = json.loads((root / "package.json").read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def version(root: Path) -> int:
    """The major to run: .nvmrc or .node-version, else engines.node's lowest."""
    for file in (root / ".nvmrc", root / ".node-version"):
        if file.is_file() and (m := re.search(r"\d+", file.read_text(encoding="utf-8"))):
            return min((n for n in NODES if n >= int(m[0])), default=NODES[-1])
    engines = package(root).get("engines")
    lowest = re.search(r"\d+", str(engines.get("node", ""))) if isinstance(engines, dict) else None
    want = int(lowest[0]) if lowest else DEFAULT
    return min((n for n in NODES if n >= want), default=NODES[-1])
