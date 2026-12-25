"""What to say when an optional extra is missing: which copy of Deprecify is running, and the
command that adds the extra to that copy. People often have two (one from uv, one in a
project's .venv), and each installer needs its own command."""

from __future__ import annotations

import sys
from importlib.util import find_spec
from pathlib import Path

# Each extra in pyproject.toml, and the modules it brings. `ui` brings none: the dashboard is
# always there, and `deprecify[ui]` still installs.
EXTRAS = {"ai": ("anthropic", "keyring"), "mcp": ("mcp",)}


def installed(extra: str) -> bool:
    return all(find_spec(module) is not None for module in EXTRAS[extra])


def installer(prefix: Path) -> str:
    """How this environment's copy was installed: "uv", "pipx", "uvx", "uv pip" or "pip"."""
    if (prefix / "uv-receipt.toml").exists():
        return "uv"
    if (prefix / "pipx_metadata.json").exists():
        return "pipx"
    if "archive-v0" in prefix.parts:  # uvx runs from uv's cache
        return "uvx"
    return "pip" if find_spec("pip") else "uv pip"  # `uv venv` makes one without pip


def command(extra: str) -> str:
    """Adds `extra` to the running copy. uv and pipx replace the whole install, so theirs
    names the extras already there too; otherwise adding one would remove the others."""
    how = installer(Path(sys.prefix))
    replaces = how in ("uv", "pipx", "uvx")
    names = [name for name in EXTRAS if name == extra or (replaces and installed(name))]
    package = f'"deprecify[{",".join(names)}]"'
    if how == "uv":
        return f"uv tool install {package}"
    if how == "pipx":
        return f"pipx install --force {package}"  # without --force, pipx changes nothing
    if how == "uvx":
        return f"uvx --from {package} deprecify"
    python = f'"{sys.executable}"' if " " in sys.executable else sys.executable
    if how == "uv pip":
        return f"uv pip install --python {python} {package}"
    return f"{python} -m pip install {package}"


def missing(feature: str, extra: str, error: ImportError | None = None) -> str:
    """The message for a `feature` that needs `extra`, such as ("the MCP server", "mcp")."""
    if error is not None and installed(extra):  # it's there, so installing it won't help
        return f"{feature} couldn't start: {error}\n  in {sys.prefix}"
    how = installer(Path(sys.prefix))
    return (
        f"{feature} needs the {extra!r} extra, which this copy of Deprecify doesn't have:\n"
        f"  {sys.prefix} ({'run' if how == 'uvx' else 'installed'} with {how})\n"
        f"Add it with:\n  {command(extra)}"
    )
