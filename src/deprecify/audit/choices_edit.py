"""Change deprecify.toml a line at a time, so what people wrote in it stays as it is."""

from __future__ import annotations

import json
import re
from pathlib import Path

from deprecify import textfile
from deprecify.audit.choices import FILE, Choices, Ignore, parse
from deprecify.licences.rules import RULES, Rules

HEADER = """# What this project has decided about Deprecify's findings. Share it with your team.
# https://deprecify.pages.dev/docs
"""
_SKIP = re.compile(r"^skip\s*=\s*\[[^\]]*\][^\n]*\n?", re.M)
_LICENCES = re.compile(r"^\[licences\][^\n]*\n(?:(?!\[)[^\n]*(?:\n|\Z))*", re.M)
_TABLE = re.compile(r"^\s*\[", re.M)


def _string(text: str) -> str:
    """A TOML string on one line. JSON's escapes are TOML's too."""
    return json.dumps(" ".join(text.split()), ensure_ascii=False).replace("\x7f", "")


def with_skip(text: str, skip: list[str]) -> str:
    line = f"skip = [{', '.join(_string(item) for item in skip)}]\n" if skip else ""
    if _SKIP.search(text):
        return _SKIP.sub(lambda _: line, text, count=1)
    first = _TABLE.search(text)  # a key must come before the first table
    at = first.start() if first else len(text)
    return text[:at] + line + ("\n" if line and first else "") + text[at:]


def with_ignore(text: str, item: Ignore) -> str:
    lines = ["[[ignore]]", f"problem = {_string(item.problem)}"]
    lines += [f"title = {_string(item.title)}"] if item.title else []
    lines += [f"reason = {_string(item.reason)}"] if item.reason else []
    lines += [f"until = {item.until.isoformat()}"] if item.until else []
    lines += [f"unless = {_string(item.unless)}"] if item.unless else []
    return without_ignore(text, item.problem).rstrip("\n") + "\n\n" + "\n".join(lines) + "\n"


def with_licences(text: str, rules: Rules) -> str:
    """Write the [licences] table again, with the comments that were in it on top."""
    lines = [f'audience = "{rules.audience}"'] if rules.chosen else []
    for rule in RULES:
        if names := sorted(name for name, said in rules.own.items() if said == rule):
            lines.append(f"{rule} = [{', '.join(map(_string, names))}]")
    table = "[licences]\n" + "\n".join(lines) + "\n" if lines else ""
    old = _LICENCES.search(text)
    if old is None:
        return text.rstrip("\n") + "\n\n" + table if table else text
    notes = "".join(f"{line}\n" for line in old[0].splitlines() if line.startswith("#"))
    table = table.replace("\n", f"\n{notes}", 1) if table else notes
    return (text[: old.start()] + table + "\n" + text[old.end() :]).rstrip("\n") + "\n"


def without_ignore(text: str, problem: str) -> str:
    """Drop the [[ignore]] blocks for `problem`: from their header to the next blank line or
    table. Comments in a block go with it."""
    kept, block, wanted = [], [], f"problem = {_string(problem)}"

    def close() -> None:
        named = any(re.sub(r"\s*=\s*", " = ", line).strip().startswith(wanted) for line in block)
        kept.extend([] if named else block)
        block.clear()

    for line in text.splitlines(keepends=True):
        if line.strip() == "[[ignore]]":
            close()
            block.append(line)
        elif block and line.strip() and not line.lstrip().startswith("["):
            block.append(line)
        else:
            close()
            kept.append(line)
    close()
    return re.sub(r"\n{3,}", "\n\n", "".join(kept))


def _facts(choices: Choices) -> tuple:
    rules = choices.licences
    ignored = [(i.problem, " ".join(i.reason.split()), str(i.until), i.unless)
               for i in choices.ignore]  # fmt: skip
    return choices.skip, (rules.audience, rules.chosen, rules.own), sorted(ignored)


def save(root: Path, choices: Choices, edit) -> None:
    """Apply `edit(text)` to the file, checking it now says what `choices` says before it's
    written: a layout this module can't edit is left alone, with a clear error."""
    path = root / FILE
    if path.is_symlink():
        raise ValueError(f"{FILE} is a link to another file: edit that one by hand")
    raw = path.read_bytes() if path.exists() else b""
    after = edit(textfile.decode(raw) or HEADER)
    if _facts(parse(after)) != _facts(choices):
        raise ValueError(f"couldn't edit {FILE} without changing something else: edit it by hand")
    textfile.write(path, after, like=raw)
