"""Command-line interface: every `deprecify` command, registered on one Typer app."""

from __future__ import annotations

import sys
from typing import Annotated

import typer

from deprecify import __version__
from deprecify.cli.agent_check_command import agent_check
from deprecify.cli.apis_command import apis
from deprecify.cli.assistants_command import assistants, mcp
from deprecify.cli.audit_command import audit
from deprecify.cli.check_command import check
from deprecify.cli.deprecations_command import deprecations
from deprecify.cli.diff_command import diff
from deprecify.cli.key_command import app as key_app
from deprecify.cli.kit_command import app as kit_app
from deprecify.cli.migrate_command import migrate_
from deprecify.cli.notices_command import notices
from deprecify.cli.scan_command import scan
from deprecify.cli.ui_command import ui

UTF8 = ("utf-8", "utf8")

app = typer.Typer(
    help="Find the APIs your code calls and the breaking changes coming for them.",
    no_args_is_help=True,
    add_completion=False,
)


def _version(value: bool) -> None:
    if value:
        typer.echo(f"deprecify {__version__}")
        raise typer.Exit()


@app.callback()
def main(
    version: Annotated[
        bool | None,
        typer.Option("--version", callback=_version, is_eager=True, help="Show version and exit."),
    ] = None,
) -> None:
    """Deprecify: know what will break your app, and fix it first."""
    _utf8()


def _utf8() -> None:
    """Read and print UTF-8 on every OS. On Windows, pipes and files otherwise use the old
    code page, which can't hold characters such as → and stops the program."""
    for stream in (sys.stdin, sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure") and (stream.encoding or "").lower() not in UTF8:
            stream.reconfigure(encoding="utf-8", errors="replace")


app.command()(audit)
app.command()(notices)
app.command()(scan)
app.command()(check)
app.command()(diff)
app.command(name="migrate")(migrate_)
app.command()(ui)
app.add_typer(key_app, name="key")
app.add_typer(kit_app, name="kit")
app.command()(apis)
app.command()(mcp)
app.command()(assistants)
app.command()(deprecations)
app.command(name="agent-check")(agent_check)

__all__ = ["app"]

if __name__ == "__main__":
    app()
