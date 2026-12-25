"""One theme for the dashboard, the HTML reports and the website: colours, letters, fonts.

`theme.css` holds all of it. The dashboard's server sends the file as it is; a report is one
file that loads nothing, so `inline()` gives the same CSS with the fonts inside it. The fonts
are under the SIL Open Font License (fonts/OFL.txt, and NOTICE).
"""

from __future__ import annotations

import re
from base64 import b64encode
from functools import cache
from importlib import resources

FONTS = ("funnel-display.woff2", "funnel-sans.woff2", "jetbrains-mono.woff2")
_URL = re.compile(r'url\("fonts/([\w-]+\.woff2)"\)')


def css() -> str:
    return (resources.files("deprecify.theme") / "theme.css").read_text(encoding="utf-8")


def font(name: str) -> bytes:
    """One of FONTS; anything else is refused, so a name can't lead out of the folder."""
    if name not in FONTS:
        raise KeyError(name)
    return (resources.files("deprecify.theme") / "fonts" / name).read_bytes()


@cache
def inline() -> str:
    """The theme with its fonts inside, for a page that must not load anything."""

    def data(found: re.Match[str]) -> str:
        return f'url("data:font/woff2;base64,{b64encode(font(found[1])).decode()}")'

    return _URL.sub(data, css())
