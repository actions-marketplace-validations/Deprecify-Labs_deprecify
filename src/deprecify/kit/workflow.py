"""The workflow a provider gives their customers: copy it into .github/workflows/, and the
"Run workflow" button (or the weekly schedule) opens pull requests that fix their code with
the provider's kit, checked by their tests. It never merges anything."""

from __future__ import annotations

import json
import re
from importlib.metadata import version

WORKFLOW = """# Fixes code that uses {provider}'s deprecated API, with {provider}'s migration kit.
# Copy this file into .github/workflows/. Pull requests are opened, never merged.
name: {provider} migration
on:
  workflow_dispatch:
  schedule: [{{cron: "0 6 * * 1"}}]
permissions: {{contents: write, pull-requests: write}}
jobs:
  migrate:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v7
      - uses: Deprecify-Labs/deprecify@{ref}
        with:
          mode: migrate
          kit: {kit}
"""


def ref() -> str:
    """The Action's release tag for this Deprecify, such as v2.0.0; main for a development build
    (2.0.1.dev3) or one with no version at all (0.0.0)."""
    installed = version("deprecify")
    released = re.fullmatch(r"\d+\.\d+\.\d+", installed) and installed != "0.0.0"
    return f"v{installed}" if released else "main"


def workflow(provider: str, kit: str) -> str:
    """The workflow for a kit published at `kit` (an https URL)."""
    return WORKFLOW.format(provider=provider, kit=json.dumps(kit), ref=ref())
