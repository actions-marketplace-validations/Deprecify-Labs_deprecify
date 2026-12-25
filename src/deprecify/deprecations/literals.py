"""Find model IDs written as string literals in code, such as model="gpt-4-0613"."""

from __future__ import annotations

import re
from collections.abc import Iterable

from deprecify.deprecations.prose import inside, spans
from deprecify.models import CallSite

# Prefixes that still mean the provider's own API: LiteLLM and OpenRouter style
# ("openai/gpt-4o"), and the Gemini API's resource names ("models/gemini-2.0-flash").
# "provider:model" is how pydantic-ai and LangChain's init_chat_model name models.
PREFIXES = {
    "openai": ("openai/", "openai:"),
    "anthropic": ("anthropic/", "anthropic:"),
    "google-genai": ("models/", "gemini/", "google/", "google-gla:", "google_genai:", "gemini:"),
    "mistral": ("mistral/", "mistralai/", "mistral:", "mistralai:"),
    "groq": ("groq/", "groq:"),
    "cohere": ("cohere/", "cohere_chat/", "cohere:"),
}


# A short quoted string that could be a model ID, with any provider prefix. Backticks are
# string quotes only in JavaScript and TypeScript; in Python and Java they mark up prose.
_QUOTED = re.compile(r"([\"'])([\w./:@-]{2,120})\1")
_QUOTED_JS = re.compile(r"([\"'`])([\w./:@-]{2,120})\1")


class LiteralFinder:
    """A `scan` hook that collects quoted model IDs while the scanner reads each file.

    Other forms are left out on purpose: Bedrock and Vertex AI IDs, such as
    "anthropic.claude-3-sonnet-20240229-v1:0", follow those platforms' own schedules,
    and the same open model on another host ("google/gemma-7b-it") isn't the one retired.
    """

    def __init__(self, models: Iterable[str]) -> None:
        self._ids = frozenset(models)
        self.sites: list[tuple[str, str, CallSite]] = []  # (language, prefix, site)

    def split(self, value: str) -> tuple[str, str] | None:
        """("openai/", "gpt-4o") for "openai/gpt-4o" or ("openai:", ...); None if no ID."""
        if value in self._ids:
            return "", value
        head, colon, tail = value.partition(":")
        if colon and tail in self._ids:
            return head + ":", tail
        parts = value.split("/")
        for cut in range(1, len(parts)):
            model = "/".join(parts[cut:])
            if model in self._ids:
                return "/".join(parts[:cut]) + "/", model
        return None

    def __call__(self, text: str, file: str, language: str) -> None:
        if not self._ids:
            return
        line, last = 1, 0
        quoted = _QUOTED_JS if language in ("JavaScript", "TypeScript") else _QUOTED
        prose = None  # a Python file's comments and docstrings, read once a model ID is found
        for match in quoted.finditer(text):
            found = self.split(match.group(2))
            if found is None:
                continue
            if prose is None:
                prose = spans(text) if language == "Python" else []
            if inside(prose, match.start()):
                continue
            line += text.count("\n", last, match.start())
            last = match.start()
            site = CallSite(file, line, found[1], "literal")
            self.sites.append((language, found[0], site))


def prefix_allowed(provider: str, prefix: str) -> bool:
    return not prefix or prefix in PREFIXES.get(provider, ())
