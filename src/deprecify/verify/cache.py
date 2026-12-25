"""Where test runs keep their downloads, so the next run doesn't fetch them again."""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

from deprecify.verify.sandbox import Docker


def folder() -> Path:
    base = os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache"
    return Path(base) / "deprecify" / "uv"


def docker() -> Docker | None:
    """A container to run in, or None when Docker isn't here or doesn't answer."""
    try:
        return Docker(folder()) if Docker.available() else None
    except (OSError, subprocess.SubprocessError):
        return None
