"""One theme: the same file everywhere, and text that can be read in both colour sets."""

import re
from itertools import pairwise
from pathlib import Path

import pytest

from deprecify import theme

PAIRS = [  # (text, what it stands on, the least contrast)
    *[(ink, back, 4.5) for ink in ("ink", "muted", "brand") for back in ("page", "card", "soft")],
    *[
        (name, back, 3)
        for name in ("critical", "high", "medium", "low", "ok")
        for back in ("page", "card")
    ],
]


def tokens() -> dict[str, str]:
    """Every custom property and its value, such as "--page" -> "light-dark(...)"."""
    return dict(re.findall(r"^  (--[\w-]+): (.+?);", theme.css(), re.M))


def _colours(night: bool) -> dict[str, str]:
    found = {}
    for name, value in tokens().items():
        pair = re.fullmatch(r"light-dark\((#\w{6}), (#\w{6})\)", value)
        if pair:
            found[name.removeprefix("--")] = pair[2 if night else 1]
    return found


def _light(colour: str) -> float:
    parts = [int(colour[i : i + 2], 16) / 255 for i in (1, 3, 5)]
    red, green, blue = [c / 12.92 if c <= 0.04 else ((c + 0.055) / 1.055) ** 2.4 for c in parts]
    return 0.2126 * red + 0.7152 * green + 0.0722 * blue


def contrast(one: str, two: str) -> float:
    dark, light = sorted((_light(one), _light(two)))
    return (light + 0.05) / (dark + 0.05)


@pytest.mark.parametrize("night", [False, True])
def test_text_can_be_read(night):
    colours = _colours(night)
    for ink, back, least in PAIRS:
        assert contrast(colours[ink], colours[back]) >= least, f"{ink} on {back}"
    assert contrast(colours["button"], "#ffffff") >= 4.5


def test_night_is_navy_and_the_four_levels_differ():
    night = _colours(True)
    red, green, blue = [int(night["page"][i : i + 2], 16) for i in (1, 3, 5)]
    assert blue > 2 * red and blue > 2 * green
    for colours in (_colours(False), night):
        levels = [colours[name] for name in ("critical", "high", "medium", "low")]
        assert len(set(levels)) == 4 and all(one != two for one, two in pairwise(levels))


def test_a_report_carries_the_same_theme_with_its_fonts_inside():
    whole = theme.inline()
    assert 'url("fonts/' not in whole and whole.count("data:font/woff2;base64,") == 3
    assert re.sub(r'url\("[^"]*"\)', "", whole) == re.sub(r'url\("[^"]*"\)', "", theme.css())
    assert all(theme.font(name)[:4] == b"wOF2" for name in theme.FONTS)
    with pytest.raises(KeyError):
        theme.font("../theme.css")


def test_the_website_wears_the_same_theme():
    """Its style sheet imports the theme, and has colours of its own only at the top."""
    site = Path(__file__).parent.parent / "website"
    styles = (site / "src/site.css").read_text(encoding="utf-8")
    assert "@import '../../src/deprecify/theme/theme.css';" in styles
    rest = re.search(r":root \{.*?\n\}\n(.*)", styles, re.S)[1]
    assert not re.search(r"#[0-9a-f]{3,8}\b|\brgba?\(|\bhsla?\(", rest)
    named = set(re.findall(r"var\((--[\w-]+)", styles))
    given = set(re.findall(r"^\s*(--[\w-]+):|[;{] (--[\w-]+):", styles, re.M))
    known = {name for pair in given for name in pair if name} | set(tokens())
    assert named <= known, named - known
    for page in (site / "src").rglob("*.tsx"):
        text = page.read_text(encoding="utf-8")
        assert "style=" not in text and not re.search(r"['\"]#[0-9a-f]{6}", text), page.name
