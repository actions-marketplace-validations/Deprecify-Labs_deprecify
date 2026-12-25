"""The website's numbers, dates and pictures come from the code, not from memory."""

import re
from pathlib import Path

import pytest

from deprecify.cli import app
from deprecify.deprecations import load
from deprecify.migrate import RECIPES
from tools import website_data

ROOT = Path(__file__).parent.parent


def test_the_timeline_matches_the_knowledge_base():
    assert website_data.OUTPUT.read_text(encoding="utf-8") == website_data.deadlines(), (
        "run: uv run python tools/website_data.py"
    )


def test_the_numbers_on_the_site_are_the_real_ones():
    config = (ROOT / "website" / "src" / "config.ts").read_text(encoding="utf-8")
    shown = {name: int(value) for name, value in re.findall(r"(\w+): (\d+),", config)}
    known = load()
    assert shown["deprecations"] == len(known.entries)
    assert shown["kbProviders"] == len({entry.provider for entry in known.entries})
    assert shown["retiredModels"] == len(known.models)
    assert shown["recipes"] == len(RECIPES)


def test_every_command_in_the_docs_exists():
    docs = (ROOT / "website/src/pages/Docs.tsx").read_text(encoding="utf-8")
    shown = set(re.findall(r"^        \['([a-z-]+)', '", docs, re.M))
    shown |= set(re.findall(r"\], \['([a-z-]+)', '", docs))
    commands = {one.name or one.callback.__name__ for one in app.registered_commands}
    commands |= {group.name for group in app.registered_groups}
    assert shown == commands


PICTURE = re.compile(r"website/public/shots/([a-z]+)\.webp")
SHOT = re.compile(r"<Shot (?:key=\S+ )?name=(?:\"([a-z]+)\"|\{)")


def test_every_picture_is_used_and_the_website_has_each_for_a_phone_too():
    pages = [p.read_text(encoding="utf-8") for p in (ROOT / "website/src/pages").glob("*.tsx")]
    named = {name for page in pages for name in SHOT.findall(page) if name}
    home = (ROOT / "website/src/pages/Home.tsx").read_text(encoding="utf-8")
    named |= set(re.findall(r"^  \['([a-z]+)', '", home, re.M))  # the two lists
    there = {path.stem for path in (ROOT / "website/public/shots").glob("*.webp")}
    pages = (ROOT / "README.md", ROOT / "docs/GUIDE.md")
    more = {name for page in pages for name in PICTURE.findall(page.read_text(encoding="utf-8"))}
    assert len(named) == 14 and there == named | {f"{name}-phone" for name in named} | more


@pytest.mark.parametrize("folder", ["docs/images", "website/public/shots"])
def test_pictures_are_small_enough_for_the_repository(folder):
    for path in (ROOT / folder).iterdir():
        assert path.stat().st_size < 1_000_000, path.name
