"""`deprecify ui`: the dashboard, served on your own machine."""

from __future__ import annotations

from pathlib import Path
from typing import Annotated

import typer

from deprecify.cli.common import Exclude, fail

MIN_PASSWORD = 12
Host = typer.Option(
    "--host",
    help="Address to listen on. Anything but 127.0.0.1 shares the dashboard with your "
    "network, so it needs a password. Put it behind HTTPS.",
)
Password = typer.Option(
    "--password",
    envvar="DEPRECIFY_UI_PASSWORD",
    help="Password for the page, at least 12 characters. Prefer the environment "
    "variable: other users on this machine can see command-line arguments.",
)


def ui(
    path: Annotated[
        Path, typer.Argument(help="Repository to show, or a report saved as JSON.")
    ] = Path("."),
    port: Annotated[int, typer.Option("--port", help="Port, or the next free one.")] = 8787,
    host: Annotated[str, Host] = "127.0.0.1",
    password: Annotated[str | None, Password] = None,
    no_browser: Annotated[
        bool, typer.Option("--no-browser", help="Print the address; don't open it.")
    ] = False,
    exclude: Exclude = None,
) -> None:
    """Open the dashboard: a health score, every problem and what to fix first."""
    try:
        from deprecify.ui.serve import LOOPBACK, run
    except ImportError as exc:
        fail(f"the dashboard couldn't start: {exc}. Install Deprecify again to repair it")
    if not path.exists() or not (path.is_dir() or path.suffix == ".json"):
        fail(f"not a directory, or a report saved as JSON: {path}")
    if not 0 <= port <= 65535:
        fail("--port must be between 0 and 65535")
    if host not in LOOPBACK and not password:
        fail(f"--host {host} shares the dashboard beyond this machine: set a --password")
    if password is not None and len(password) < MIN_PASSWORD:
        fail(f"--password must be at least {MIN_PASSWORD} characters")
    try:
        run(
            path,
            host=host,
            port=port,
            exclude=exclude or [],
            password=password,
            open_browser=not no_browser,
            say=lambda text: typer.echo(text, err=True),
        )
    except ValueError as exc:  # a file that isn't a report
        fail(str(exc))
    except OSError as exc:
        fail(f"can't listen on {host}:{port}: {exc}")
