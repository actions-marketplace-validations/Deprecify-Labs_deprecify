"""Retired model IDs -> the model their provider names, where the code or a settings file
chooses the model: `model="gpt-4"`, `"model": "gpt-4"`, `model: gpt-4`, `OPENAI_MODEL=gpt-4`,
and in Java, Kotlin and JS builders, `.model("gpt-4")`.

Only where the provider's notice names exactly one replacement (the knowledge base's
`replacements`), following chains to a model that isn't retired. Other mentions, such as a
price table keyed by model name or a test's expected value, are left alone and noted:
renaming them would change what they mean.
"""

from __future__ import annotations

import re

from deprecify.migrate.model import Note
from deprecify.migrate.recipe import Recipe

# A model setting, up to where the ID starts: model=, "model": ", modelId: ', FOO_MODEL=,
# and builder calls in Java, Kotlin and JS SDKs: .model("gpt-4o"), .modelId("...")
SETTING = (
    r"((?:(?:\b(?:model|model_name|model_id|modelId|modelName|engine)\b"
    r"""|\b[A-Z0-9_]*MODEL[A-Z0-9_]*\b)["']?\s*[:=]\s*["'`]?"""
    r"""|\.(?:model|modelId|modelName)\s*\(\s*["'`])(?:[\w.-]+[/:])?)"""
)


class ModelIds(Recipe):
    """`choices`: old ID -> the one a person picked, where the provider names several.
    `only`: the entries to fix, when it isn't every retired model."""

    id = "model-ids"
    title = "Retired model IDs to the replacement their provider names"
    suffixes = ("",)  # code in any language, and .env, YAML and other settings files

    def __init__(self, choices: dict[str, str] | None = None, only: frozenset[str] = frozenset()):
        self.choices, self.only = choices or {}, only

    def matches(self, entry) -> bool:
        return bool(entry.models) and (not self.only or entry.id in self.only)

    def rewrite(self, text, file, sites, kb):
        lines, notes, left = text.splitlines(keepends=True), [], []
        for site in sites:
            if site.kind not in ("literal", "config") or not 0 < site.line <= len(lines):
                continue
            entry = kb.models[site.symbol][0]
            new = self.choices.get(site.symbol) or kb.final(site.symbol)
            pattern = SETTING + rf"{re.escape(site.symbol)}(?![\w.\-])"
            line = lines[site.line - 1]
            if not re.search(pattern, line):
                left.append(site.line)
            elif new is None:
                message = f"{site.symbol} isn't changed: {entry.provider} names no single model"
                notes.append(Note(file, site.line, self.id, f"{message}. {entry.replacement}"))
            else:
                lines[site.line - 1] = re.sub(pattern, lambda m, new=new: m.group(1) + new, line)
                message = f"{site.symbol} -> {new}. Check that requests using it still work"
                notes.append(Note(file, site.line, self.id, f"{message}: {entry.source}"))
        if left:
            message = (f"{len(left)} more mention(s) of retired models weren't changed, because "
                       "they don't set a model (model=, \"model\":, .model(...), "
                       "*_MODEL=)")  # fmt: skip
            notes.append(Note(file, min(left), self.id, message))
        return "".join(lines), notes
