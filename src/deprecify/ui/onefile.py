"""The dashboard and a report as one HTML file that anybody can open: scripts, styles, fonts and
the report are inside it, and it loads nothing. The page's own rules say so to the browser."""

from __future__ import annotations

import json
from base64 import b64encode
from functools import cache
from hashlib import sha256
from html import escape
from importlib import resources
from pathlib import PurePosixPath
from string import Template

import tree_sitter_javascript
from tree_sitter import Language, Node, Parser

from deprecify import theme
from deprecify.ui.assets import ASSETS

START = "app.js"
NAMED = {"function_declaration", "generator_function_declaration", "class_declaration"}


def _parsed(name: str) -> Node:
    return Parser(Language(tree_sitter_javascript.language())).parse(ASSETS[name]).root_node


def _wanted(node: Node, name: str) -> str:
    """The file that an import names: "../dom.js" in "pages/fix.js" is "dom.js"."""
    source = node.child_by_field_name("source").named_children[0].text.decode()
    folder = PurePosixPath(name).parent
    while source.startswith("../"):
        source, folder = source[3:], folder.parent
    return (folder / source.removeprefix("./")).as_posix()


def _names(made: Node) -> list[str]:
    each = [made] if made.type in NAMED else made.named_children
    return [name.text.decode() for one in each if (name := one.child_by_field_name("name"))]


def _block(name: str, shared: list[str], done: set[str]) -> str:
    """A script in a scope of its own, after the ones it imports. What it exports is `shared`."""
    if name in done:
        return ""
    done.add(name)
    before, body, at, code = "", [], 0, ASSETS[name]
    for node in _parsed(name).named_children:
        if node.type not in ("import_statement", "export_statement"):
            continue
        body.append(code[at : node.start_byte].decode())
        at, made = node.end_byte, node.child_by_field_name("declaration")
        if node.type == "import_statement":
            before += _block(_wanted(node, name), shared, done)
        elif made is not None:
            names, text = _names(made), made.text.decode()
            shared += names
            one = made.type in NAMED  # else "const a = 1, b = 2;"
            body.append(f"{names[0]} = {text};" if one else text.split(" ", 1)[1])
    return f"{before}{{\n{''.join(body)}{code[at:].decode()}}}\n"


@cache
def script() -> str:
    shared: list[str] = []
    blocks = _block(START, shared, set())
    icon = b64encode(ASSETS["icon.svg"]).decode()
    blocks = blocks.replace('"assets/icon.svg"', f'"data:image/svg+xml;base64,{icon}"')
    return f"let {', '.join(shared)};\n{blocks}"


def page(report: dict) -> str:
    """`report`: what `deprecify audit --json` gives."""
    told = json.dumps(report, ensure_ascii=False, separators=(",", ":"))
    empty = (resources.files("deprecify.ui") / "onefile.html").read_text(encoding="utf-8")
    return Template(empty).substitute(
        hash=b64encode(sha256(script().encode()).digest()).decode(),
        title=escape(f"{report['repo']['name']} · Deprecify"),
        icon=f"data:image/svg+xml;base64,{b64encode(ASSETS['icon.svg']).decode()}",
        styles=theme.inline() + ASSETS["app.css"].decode(),
        report=told.replace("<", "\\u003c"),  # nothing in it can end the script
        script=script(),
    )
