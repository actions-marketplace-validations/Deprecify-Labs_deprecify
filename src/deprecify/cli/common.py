"""Options and helpers shared by the commands."""

from __future__ import annotations

from enum import StrEnum
from pathlib import Path
from typing import Annotated

import typer

from deprecify.known_apis import MAVEN, NPM, PYPI

ECOSYSTEM_NAMES = {
    "python": PYPI, "py": PYPI, "pypi": PYPI,
    "javascript": NPM, "typescript": NPM, "js": NPM, "ts": NPM, "npm": NPM,
    "java": MAVEN, "maven": MAVEN, "gradle": MAVEN,
}  # fmt: skip


class Format(StrEnum):
    text = "text"
    json = "json"
    markdown = "markdown"
    sarif = "sarif"
    html = "html"


Output = Annotated[
    Path | None, typer.Option("--output", "-o", help="Write the report to this file.")
]
Ecosystems = Annotated[
    list[str] | None,
    typer.Option("--ecosystem", "-e", help="Only this language: python, js or java. Repeatable."),
]
Providers = Annotated[
    list[str] | None,
    typer.Option("--provider", "-p", help="Only this API provider, e.g. openai. Repeatable."),
]
Exclude = Annotated[
    list[str] | None,
    typer.Option("--exclude", "-x", help="Skip folders or files matching this glob. Repeatable."),
]
ShowAll = Annotated[bool, typer.Option("--all", help="Show every place, not only the first five.")]
KbPaths = Annotated[
    list[Path] | None,
    typer.Option("--kb", help="Extra knowledge-base TOML file or folder. Repeatable."),
]
KitPaths = Annotated[
    list[Path] | None,
    typer.Option("--kit", help="A provider's migration kit (TOML): its deprecations and fixes."),
]


def fmt(choices: str) -> typer.models.OptionInfo:
    """The --format option, listing the formats a command supports."""
    return typer.Option("--format", "-f", help=f"Output format: {choices}.")


def keep(
    ecosystem: str | set[str], provider: str, wanted: set[str], providers: list[str] | None
) -> bool:
    """Whether a result passes the --ecosystem and --provider filters."""
    found = {ecosystem} if isinstance(ecosystem, str) else ecosystem
    return (not wanted or bool(found & wanted)) and (not providers or provider in providers)


def ecosystems(values: list[str] | None) -> set[str]:
    """Turn --ecosystem values into registry ecosystems. Exits with code 2 on a typo."""
    found = set()
    for value in values or ():
        name = ECOSYSTEM_NAMES.get(value.lower())
        if name is None:
            fail(f"unknown ecosystem {value!r}: use python, js or java")
        found.add(name)
    return found


def fail(message: str, code: int = 2) -> None:
    typer.echo(f"error: {message}", err=True)
    raise typer.Exit(code=code)


def say(text: str) -> None:
    """What a long command is doing now, beside its report and not in it."""
    typer.echo(f"{text}...", err=True)


def emit(text: str, output: Path | None) -> None:
    """Print a report, or write it to a file and say where."""
    if output is None:
        typer.echo(text, nl=False)
        return
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(text, encoding="utf-8")
    typer.echo(f"Wrote {output}", err=True)
