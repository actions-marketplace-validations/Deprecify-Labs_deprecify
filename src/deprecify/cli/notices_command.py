"""`deprecify notices`: the file with the licences of every package an app ships."""

from __future__ import annotations

from pathlib import Path
from typing import Annotated

import typer

from deprecify.audit import audit
from deprecify.audit.notices import notices_file
from deprecify.cli.common import Exclude, Output, emit, fail

Offline = typer.Option("--offline", help="Ask no registry: use what is known on this computer.")


def notices(
    path: Annotated[Path, typer.Argument(help="Repository to read.")] = Path("."),
    output: Output = None,
    offline: Annotated[bool, Offline] = False,
    exclude: Exclude = None,
) -> None:
    """Write the licences and copyrights of every package your app ships, to give out with it."""
    try:
        found = audit(path, exclude=exclude or (), offline=offline, remember=False)
    except NotADirectoryError as exc:
        fail(str(exc))
    emit(notices_file(found), output)
