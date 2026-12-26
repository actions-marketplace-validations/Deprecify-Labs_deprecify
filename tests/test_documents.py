"""Links in the documents lead somewhere: to a file, and to a heading that exists."""

import re
import sys
from pathlib import Path
from types import ModuleType

import pytest

ROOT = Path(__file__).parent.parent
RAW = "https://raw.githubusercontent.com/Deprecify-Labs/deprecify/main/"
BLOB = re.compile(r"https://github\.com/Deprecify-Labs/deprecify/(?:blob|tree)/main/")
PAGES = ["README.md", "ACCESSIBILITY.md", "CHANGELOG.md", "CONTRIBUTING.md", "SECURITY.md",
         "benchmarks/RESULTS.md",
         "docs/ARCHITECTURE.md", "docs/GUIDE.md", "docs/LIMITATIONS.md", "docs/brand/README.md",
         "website/README.md"]  # fmt: skip
_CODE = re.compile(r"^```.*?^```", re.M | re.S)
_LINK = re.compile(r"\]\(<?([^)\s>]+)>?\)|\b(?:href|src)=\"([^\"]+)\"")


def links(text: str) -> list[str]:
    return [a or b for a, b in _LINK.findall(_CODE.sub("", text))]


def anchors(path: Path) -> set[str]:
    """The names GitHub gives to the headings of a page."""
    found: dict[str, int] = {}
    names = set()
    for title in re.findall(r"^#+ (.+)$", _CODE.sub("", path.read_text(encoding="utf-8")), re.M):
        plain = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", title).lower().strip()
        name = re.sub(r"[^\w\- ]", "", plain).replace(" ", "-")
        count = found[name] = found.get(name, -1) + 1
        names.add(f"{name}-{count}" if count else name)
    return names


@pytest.mark.parametrize("page", PAGES)
def test_every_link_leads_somewhere(page):
    here = ROOT / page
    lost = []
    for link in links(here.read_text(encoding="utf-8")):
        base, target = here.parent, link
        if BLOB.match(link) or link.startswith(RAW):
            base, target = ROOT, BLOB.sub("", link).removeprefix(RAW)
        elif re.match(r"[a-z]+:", link):
            continue  # another site
        file, _, heading = target.partition("#")
        at = base / file if file else here
        if not at.exists() or (heading and at.suffix == ".md" and heading not in anchors(at)):
            lost.append(link)
    assert not lost, f"{page} links to what isn't there: {lost}"


def test_pypi_shows_the_readme_with_whole_addresses(monkeypatch):
    """It has none of the files that the README links to: hatch_build.py names their place."""
    build = ModuleType("hatchling.metadata.plugin.interface")  # there only while a package is built
    build.MetadataHookInterface = object
    monkeypatch.setitem(sys.modules, build.__name__, build)
    from hatch_build import whole

    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    ours = [link for link in links(readme) if not re.match(r"[a-z]+:|#", link)]
    shown = links(whole(readme))
    assert len(ours) > 20 and all(re.match(r"https://|#", link) for link in shown)
    for link in ours:
        assert (
            f"{RAW}{link}"
            if link.endswith((".png", ".jpg", ".webp"))
            else f"https://github.com/Deprecify-Labs/deprecify/blob/main/{link}"
        ) in shown
