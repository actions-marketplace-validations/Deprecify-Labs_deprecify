"""`deprecify audit`: everything the dashboard finds, in the terminal or in a file."""

from __future__ import annotations

from enum import StrEnum
from pathlib import Path
from typing import Annotated

import typer

from deprecify.audit import SEVERITIES, Audit
from deprecify.audit import audit as run_audit
from deprecify.audit.since import since as compare
from deprecify.cli.common import Exclude, KbPaths, KitPaths, ShowAll, emit, fail
from deprecify.deprecations import KnowledgeBaseError
from deprecify.kit.load import knowledge_base, load_kit
from deprecify.output import audit_html, audit_json, audit_markdown, audit_sarif, audit_text
from deprecify.ui import saved


class Shape(StrEnum):
    text = "text"
    json = "json"
    sarif = "sarif"
    markdown = "markdown"
    html = "html"


ENDINGS = {".json": Shape.json, ".sarif": Shape.sarif, ".md": Shape.markdown,
           ".html": Shape.html, ".txt": Shape.text}  # fmt: skip
FormatOption = typer.Option(
    "--format", "-f", help="Output format: text, json, sarif, markdown or html."
)
Outputs = typer.Option(
    "--output", "-o",
    help="Write the report to this file. Repeatable: without --format, each file's ending says "
    "its format (.json, .sarif, .md, .html, .txt).",
)  # fmt: skip
Offline = typer.Option(
    "--offline", help="Download nothing and ask no registry. What is kept from before is used."
)
FailOn = typer.Option(
    "--fail-on",
    help="Exit with code 1 when a problem is this serious or worse: critical, high, medium or low. "
    "With --since, only new problems count.",
)
SinceOption = typer.Option(
    "--since", help="Compare with a report saved before (.json): what is new, and what is gone."
)
WithCode = typer.Option(
    "--with-code", help="With html: put the lines around each place in it. Keys stay hidden."
)


def _write(found: Audit, shape: Shape, with_code: bool, places: int) -> str:
    if shape is Shape.html:
        return audit_html.render(found, with_code)
    if shape is Shape.text:
        return audit_text.render(found, show_places=places)
    return {Shape.json: audit_json, Shape.sarif: audit_sarif,
            Shape.markdown: audit_markdown}[shape].render(found)  # fmt: skip


def audit(
    path: Annotated[Path, typer.Argument(help="Repository to check.")] = Path("."),
    output_format: Annotated[Shape | None, FormatOption] = None,
    as_json: Annotated[bool, typer.Option("--json", help="Same as --format json.")] = False,
    output: Annotated[list[Path] | None, Outputs] = None,
    fail_on: Annotated[str | None, FailOn] = None,
    since: Annotated[Path | None, SinceOption] = None,
    with_code: Annotated[bool, WithCode] = False,
    offline: Annotated[bool, Offline] = False,
    kb: KbPaths = None,
    kit: KitPaths = None,
    show_all: ShowAll = False,
    exclude: Exclude = None,
) -> None:
    """Check everything: a health score, shutdowns, security, your own code, packages, licences."""
    if fail_on is not None and fail_on not in SEVERITIES:
        fail(f"--fail-on must be one of {', '.join(SEVERITIES)}")
    asked = Shape.json if as_json else output_format
    try:
        before = saved.read(since) if since else None
        known = knowledge_base([load_kit(k) for k in kit or ()], kb or ())
        found = run_audit(path, exclude=exclude or (), knowledge_base=known, offline=offline)
    except (NotADirectoryError, KnowledgeBaseError, ValueError) as exc:
        fail(str(exc))
    if before is not None:
        found.since = compare(found.problems, before)
    for file in output or [None]:
        shape = asked or (ENDINGS.get(file.suffix.lower()) if file else None) or Shape.text
        emit(_write(found, shape, with_code, 10**9 if show_all else 5), file)
    counted = found.since.new if found.since else found.problems
    if fail_on is not None and any(
        SEVERITIES.index(p.severity) <= SEVERITIES.index(fail_on) for p in counted
    ):
        raise typer.Exit(code=1)
