"""Settings of this computer, not of a project: what may use the internet, and the colours.
A project's own choices are in its deprecify.toml (audit/choices.py)."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, fields
from pathlib import Path

from deprecify.places import data_folder, write_whole

COLOURS = ("light", "dark", "auto")


@dataclass
class Settings:
    colours: str = "light"
    security_list: bool = True  # one download a day; it sends nothing about you or your code
    lookups: bool = True  # newest versions and licences: asks PyPI, npm or Maven by package name


def _path() -> Path:
    return data_folder() / "settings.json"


def changed(settings: Settings, new: dict) -> Settings:
    """`settings` with the valid parts of `new`. Raises ValueError for anything else."""
    known = {f.name: f.default for f in fields(Settings)}
    for name, value in new.items():
        if name not in known or type(value) is not type(known[name]):
            raise ValueError(f"unknown setting: {name}")
        if name == "colours" and value not in COLOURS:
            raise ValueError(f"colours must be one of {', '.join(COLOURS)}")
    return Settings(**{**asdict(settings), **new})


def load() -> Settings:
    try:
        return changed(Settings(), json.loads(_path().read_text(encoding="utf-8")))
    except (OSError, ValueError, TypeError, AttributeError):
        return Settings()


def save(settings: Settings) -> None:
    write_whole(_path(), json.dumps(asdict(settings), indent=1).encode())
