"""PyPI shows the README too, but has none of the files it links to. So the package gets a copy
in which each of those links is a whole address on GitHub."""

from __future__ import annotations

import re
from pathlib import Path

from hatchling.metadata.plugin.interface import MetadataHookInterface

REPO = "Deprecify-Labs/deprecify"
PICTURES = (".jpg", ".png", ".svg", ".webp")
# [text](docs/GUIDE.md), src="docs/x.png" and href="docs/x.md", but not https:, mailto: or #here
LINK = re.compile(r"(\]\(|\b(?:href|src)=\")(?![a-z]+:|#)([^)\"\s]+)")


def whole(text: str) -> str:
    def address(link: re.Match[str]) -> str:
        before, path = link.groups()
        if path.endswith(PICTURES):
            return f"{before}https://raw.githubusercontent.com/{REPO}/main/{path}"
        return f"{before}https://github.com/{REPO}/blob/main/{path}"

    return LINK.sub(address, text)


class Readme(MetadataHookInterface):
    def update(self, metadata: dict) -> None:
        text = Path(self.root, "README.md").read_text(encoding="utf-8")
        metadata["readme"] = {"content-type": "text/markdown", "text": whole(text)}
