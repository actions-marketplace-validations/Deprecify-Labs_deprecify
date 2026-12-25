"""The dashboard's scripts and styles: safe by the way they're written, and all of one piece."""

import re
from importlib import resources
from pathlib import PurePosixPath

import pytest
import tree_sitter_javascript
from tree_sitter import Language, Parser

from deprecify import theme
from deprecify.ui.assets import ASSETS
from tests.test_theme import tokens

SCRIPTS = {name: body.decode() for name, body in ASSETS.items() if name.endswith(".js")}
PARSER = Parser(Language(tree_sitter_javascript.language()))
IMPORT = re.compile(r'^import \{([^}]*)\} from "([^"]+)";', re.M)
EXPORT = re.compile(r"^export (?:async )?(?:const|let|function|class) (\w+)", re.M)


def _page() -> str:
    return (resources.files("deprecify.ui") / "static" / "index.html").read_text(encoding="utf-8")


@pytest.mark.parametrize("name", SCRIPTS)
def test_a_script_never_builds_html_from_strings(name):
    text = SCRIPTS[name].replace("http://www.w3.org/2000/svg", "")  # a name, not an address
    assert not PARSER.parse(text.encode()).root_node.has_error
    for risky in ("innerHTML", "outerHTML", "insertAdjacentHTML", "document.write", "eval(",
                  "new Function", "http://", "importScripts"):  # fmt: skip
        assert risky not in text, risky


def test_the_page_runs_nothing_inline_and_loads_nothing_from_the_web():
    page = _page()
    assert not re.search(r"<script(?![^>]*\bsrc=)", page) and "style=" not in page
    assert not re.search(r"(src|href)=\"(https?:)?//", page + "".join(SCRIPTS.values()))
    styles = ASSETS["app.css"].decode() + theme.css()
    assert "@import" not in styles and not re.search(r"url\(\"?(https?:)?//", styles)


def test_every_import_names_something_that_is_exported():
    exported = {name: set(EXPORT.findall(text)) for name, text in SCRIPTS.items()}
    for name, text in SCRIPTS.items():
        for wanted, source in IMPORT.findall(text):
            path = PurePosixPath(name).parent / source
            parts = [p for p in path.parts if p != "."]
            while ".." in parts:
                at = parts.index("..")
                del parts[at - 1 : at + 1]
            target = "/".join(parts)
            missing = {w.strip() for w in wanted.split(",") if w.strip()} - exported[target]
            assert not missing, f"{name} imports {missing} from {target}"


def test_every_icon_is_drawn():
    drawn = set(re.findall(r"^  (\w+): \"M", SCRIPTS["dom.js"], re.M))
    pages = SCRIPTS["pages.js"]
    asked = set(re.findall(r"icon\(\"(\w+)\"\)", "".join(SCRIPTS.values())))
    asked |= set(re.findall(r"icon: \"(\w+)\"", pages))
    shown = [line for line in pages.split("\n") if "title:" in line and "icon:" not in line]
    asked |= {re.match(r"\s*(\w+):", line)[1] for line in shown if "hidden" not in line}
    assert len(asked) > 8 and not asked - drawn


def test_the_styles_take_every_colour_from_the_theme():
    styles = ASSETS["app.css"].decode()
    used = set(re.findall(r"var\((--[\w-]+)\)", styles + "".join(SCRIPTS.values())))
    assert used - set(tokens()) <= {"--height"}  # set by the page: how high the sun stands
    fixed = set(re.findall(r"#[0-9a-f]{3,8}\b", styles))
    assert fixed <= {"#fff", "#e3eaff", "#b9c5ec", "#8fabff", "#ffffff14", "#ffffff24"}
