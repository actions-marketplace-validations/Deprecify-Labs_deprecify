"""Why a file couldn't be read, in words a person can act on, not a Python exception name."""

from __future__ import annotations

import configparser
import json
import tomllib
from xml.etree.ElementTree import ParseError

# The first that fits, so the order matters: an XML error is a syntax error too.
REASONS: list[tuple[type[BaseException], str]] = [
    (UnicodeDecodeError, "isn't UTF-8 text"),
    (json.JSONDecodeError, "isn't valid JSON (line {0.lineno}: {0.msg})"),
    (tomllib.TOMLDecodeError, "isn't valid TOML ({0})"),
    (ParseError, "isn't valid XML ({0})"),
    (configparser.Error, "isn't a valid settings file"),
    (SyntaxError, "doesn't parse (line {0.lineno}: {0.msg})"),
    (PermissionError, "no permission to read it"),
    (FileNotFoundError, "a link to a file that isn't there, or removed during the scan"),
    (IsADirectoryError, "a folder, not a file"),
    (RecursionError, "nested too deeply to read"),
    (AttributeError, "not the shape this kind of file has"),
]


def why(exc: BaseException) -> str:
    """The reason `exc` stopped a file being read, such as "isn't UTF-8 text"."""
    for kind, reason in REASONS:
        if isinstance(exc, kind):
            return reason.format(exc)
    if isinstance(exc, OSError):
        return exc.strerror or str(exc)
    return f"{exc.__class__.__name__}: {exc}"
