"""`new OpenAIApi(new Configuration({ apiKey }))` -> `new OpenAI({ apiKey })`.

Also the two-statement form, `const configuration = new Configuration({...})` then
`new OpenAIApi(configuration)`: the first statement goes when nothing else uses it. A
Configuration with options the new client can't take is left alone, with a note.
"""

from __future__ import annotations

from collections import Counter

from tree_sitter import Node

from deprecify.migrate.model import Note
from deprecify.migrate.recipes.openai_node import names as n
from deprecify.migrate.recipes.openai_node.imports import Imports
from deprecify.migrate.recipes.treeedits import Edit, descendants, line, replace, text

KEYS = {"apiKey": "apiKey", "organization": "organization", "basePath": "baseURL"}


def _options(obj: Node | None) -> tuple[str, list[str]]:
    """The new client's options, as text, and the v3 keys it doesn't take."""
    if obj is None:
        return "", []
    if obj.type != "object":
        return "", [text(obj)]
    bad, splices = [], []
    for prop in (p for p in obj.named_children if p.type != "comment"):
        key_node = prop.child_by_field_name("key") if prop.type == "pair" else prop
        key = text(key_node).strip("'\"")
        if prop.type not in ("pair", "shorthand_property_identifier") or key not in KEYS:
            bad.append(key[:30])
        elif KEYS[key] != key:
            new = KEYS[key] if prop.type == "pair" else f"{KEYS[key]}: {key}"
            splices.append(
                (key_node.start_byte - obj.start_byte, key_node.end_byte - obj.start_byte, new)
            )
    out = text(obj)
    for start, end, new in sorted(splices, reverse=True):
        out = out[:start] + new + out[end:]  # ASCII keys: byte and character offsets agree
    return ("" if obj.named_child_count == 0 else out), bad


def _made_by(node: Node, name: str | None) -> bool:
    return (
        name is not None
        and node.type == "new_expression"
        and text(node.child_by_field_name("constructor")) == name
    )


def _first(node: Node) -> Node | None:
    args = node.child_by_field_name("arguments")
    return args.named_children[0] if args is not None and args.named_children else None


def _removal(declarator: Node | None, source: bytes) -> Edit | None:
    """Takes out the statement that declares only this name, unless it's exported."""
    statement = declarator.parent if declarator is not None else None
    if statement is None or statement.named_child_count != 1:
        return None
    if statement.parent is not None and statement.parent.type == "export_statement":
        return None
    end = statement.end_byte
    end += 2 if source[end : end + 2] == b"\r\n" else 1 if source[end : end + 1] == b"\n" else 0
    return Edit(statement.start_byte, end, "")


def rewrite(root: Node, found: Imports, file: str, recipe: str) -> tuple[list[Edit], list[Note]]:
    api, config = found.local.get("OpenAIApi"), found.local.get("Configuration")
    declared = {}  # name -> its declarator, for `const configuration = new Configuration(...)`
    for node in descendants(root):
        value = node.child_by_field_name("value") if node.type == "variable_declarator" else None
        if value is not None and _made_by(value, config):
            declared[text(node.child_by_field_name("name"))] = node
    uses = Counter(text(x) for x in descendants(root) if x.type == "identifier")
    edits: list[Edit] = []
    notes: list[Note] = []

    def say(node: Node, message: str) -> None:
        notes.append(Note(file, line(node), recipe, message))

    for node in (x for x in descendants(root) if _made_by(x, api)):
        arg, removal = _first(node), []
        if arg is not None and not _made_by(arg, config):  # its Configuration, by name
            name = text(arg)
            made = _removal(declared.get(name), root.text or b"") if uses[name] == 2 else None
            if made is None:
                say(node, n.UNSEEN_NOTE.format(arg=name))
                continue
            arg, removal = declared[name].child_by_field_name("value"), [made]
        options, bad = _options(_first(arg) if arg is not None else None)
        if bad:
            say(node, n.OPTIONS_NOTE.format(keys=", ".join(bad)))
            continue
        edits += [replace(node, f"new {found.cls}({options})"), *removal]
        if not any(note.message == n.KEY_NOTE for note in notes):
            say(node, n.KEY_NOTE)
    return edits, notes
