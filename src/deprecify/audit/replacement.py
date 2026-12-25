"""What to use instead of something that's going away, and the recipe that changes it."""

from __future__ import annotations

from deprecify.deprecations import Finding, KnowledgeBase
from deprecify.migrate.recipes import RECIPES


def recipes(finding: Finding) -> list[str]:
    """The recipes that can fix it. A model is only replaced where its provider names one."""
    entry = finding.deprecation
    named = any(site.symbol in entry.replacements for site in finding.sites)
    return [r.id for r in RECIPES if r.matches(entry) and (named or r.id != "model-ids")]


def options(finding: Finding, knowledge_base: KnowledgeBase) -> dict[str, list[str]]:
    """Models used here whose provider names several to choose from: {old: [new, ...]}."""
    used = {s.symbol for s in finding.sites} & set(finding.deprecation.options)
    return {model: knowledge_base.choices(model) for model in sorted(used)}


def fix(finding: Finding, knowledge_base: KnowledgeBase) -> str:
    """The provider's own words. A model whose replacement is retired too gets the last one in
    the line, which is where the recipe moves it, so nobody has to change it twice."""
    entry = finding.deprecation
    used = {site.symbol for site in finding.sites} & set(entry.replacements)
    last = {knowledge_base.final(model) for model in used} - {None}
    retired = {entry.replacements[model] for model in used} & set(knowledge_base.models)
    if retired and last:
        going = f"{_names(retired)}, but {'it is' if len(retired) == 1 else 'they are'} retired too"
        return f"Use {_names(last)}. The provider first named {going}."
    text = entry.replacement
    return f"Use instead: {text}" if text else ""


def _names(models: set[str]) -> str:
    first, *rest = sorted(models)
    return f"{first} or {', '.join(rest)}" if rest else first
