"""`deprecify migrate`: fix what `check` finds, with tested recipes. A dry run by default."""

from __future__ import annotations

from functools import partial
from pathlib import Path
from typing import Annotated

import typer

from deprecify.cli.ai_options import AllowLlm, MaxCost, MaxFixes, MonthlyCap, proposer
from deprecify.cli.common import Exclude, Format, KitPaths, Output, emit, fail, fmt, say
from deprecify.cli.verify_options import Mock, Sandbox, Timeout, Verify, Where, mock_specs, sandbox
from deprecify.deprecations import KnowledgeBaseError
from deprecify.kit.load import knowledge_base, load_kit
from deprecify.kit.recipe import KitRecipe
from deprecify.migrate import RECIPES, WriteError, apply, migrate
from deprecify.output import migrate_text, pr_text, verify_text
from deprecify.verify import verify

Apply = typer.Option("--apply", help="Write the changes. Without it, show them as a diff.")
Recipes = typer.Option("--recipe", "-r", help="Run only this recipe (see --list). Repeatable.")
ListRecipes = typer.Option("--list", help="List the recipes and what they fix.")


def migrate_(
    path: Annotated[Path, typer.Argument(help="Repository to migrate.")] = Path("."),
    write: Annotated[bool, Apply] = False,
    recipe: Annotated[list[str] | None, Recipes] = None,
    show: Annotated[bool, ListRecipes] = False,
    output_format: Annotated[Format, fmt("text, json or markdown")] = Format.text,
    as_json: Annotated[bool, typer.Option("--json", help="Same as --format json.")] = False,
    output: Output = None,
    exclude: Exclude = None,
    check: Annotated[bool, Verify] = False,
    where: Annotated[Where, Sandbox] = Where.docker,
    timeout: Annotated[int, Timeout] = 900,
    allow_llm: Annotated[bool, AllowLlm] = False,
    max_cost: Annotated[float, MaxCost] = 2.00,
    monthly_cap: Annotated[float | None, MonthlyCap] = None,
    max_fixes: Annotated[int, MaxFixes] = 5,
    mock: Annotated[list[str] | None, Mock] = None,
    kit: KitPaths = None,
) -> None:
    """Fix deprecated API calls and retired model IDs with tested recipes."""
    try:
        kits = [load_kit(k) for k in kit or ()]
        known, extra = (knowledge_base(kits), [KitRecipe(kits)]) if kits else (None, [])
    except KnowledgeBaseError as exc:
        fail(str(exc))
    if show:
        return _list_recipes([*RECIPES, *extra])
    chosen = Format.json if as_json else output_format
    if chosen not in (Format.text, Format.json, Format.markdown):
        fail("migrate supports --format text, json or markdown (a pull request's description)")
    try:
        remigrate = partial(migrate, knowledge_base=known, extra=extra)
        report = remigrate(path, recipe or (), exclude=exclude or ())
    except (NotADirectoryError, KnowledgeBaseError, ValueError) as exc:
        fail(str(exc))
    checked, propose, specs = None, None, mock_specs(mock)  # options first, before any test
    if allow_llm:
        propose = proposer(path, check, max_cost, monthly_cap, max_fixes, exclude or [], say)
    if check:
        checked = verify(report, sandbox(where), exclude=exclude or (), timeout=timeout,
                         say=say, propose=propose, mock=specs, remigrate=remigrate)  # fmt: skip
        report = checked.kept  # show and write only what broke no test
    # A pull request's description explains the old code, so it comes before the changes.
    body = pr_text.render_pr(report, checked) if chosen == Format.markdown else ""
    if write:
        try:
            apply(report)
        except WriteError as exc:
            fail(str(exc))
    emit(body or _report(report, checked, chosen, applied=write), output)
    if checked and checked.broken:
        raise typer.Exit(code=1)


def _list_recipes(recipes: list) -> None:
    for item in recipes:
        typer.echo(f"{item.id}\n    {item.title}")
        if item.entries:
            typer.echo(f"    fixes: {', '.join(item.entries)}")


def _report(report, checked, chosen: Format, applied: bool) -> str:
    if chosen == Format.json:
        return migrate_text.render_json(report, checked and verify_text.to_dict(checked))
    tested = verify_text.render(checked) if checked else []
    after = verify_text.summary(checked) if checked else ""
    return migrate_text.render(report, applied=applied, extra=tested, after=after)
