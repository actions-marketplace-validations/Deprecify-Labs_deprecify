"""`deprecify deprecations`: what the knowledge base knows, most urgent first."""

from __future__ import annotations

import json
from dataclasses import asdict
from datetime import date
from typing import Annotated

from deprecify.cli.common import Format, KbPaths, Output, Providers, emit, fail, fmt
from deprecify.deprecations import BUCKETS, KnowledgeBaseError, bucket, load
from deprecify.output.labels import ICON, deadline, plural


def deprecations(
    provider: Providers = None,
    output_format: Annotated[Format, fmt("text or json")] = Format.text,
    kb: KbPaths = None,
    output: Output = None,
) -> None:
    """List every deprecation Deprecify checks for, with its deadline and source."""
    if output_format not in (Format.text, Format.json):
        fail("deprecations supports --format text or json")
    try:
        entries = load(kb or ()).entries
    except KnowledgeBaseError as exc:
        fail(str(exc))
    entries = [e for e in entries if not provider or e.provider in provider]
    today = date.today()
    entries.sort(key=lambda e: (BUCKETS.index(bucket(e, today)), e.sunset or date.max, e.id))
    if output_format == Format.json:
        data = [{**asdict(e), "bucket": bucket(e, today)} for e in entries]
        emit(json.dumps(data, indent=2, default=str) + "\n", output)
        return
    lines = [f"{plural(len(entries), 'deprecation')}, as of {today:%d %b %Y}"]
    lines += (f"{ICON[bucket(e, today)]} {e.id:46} {e.provider:14} {deadline(e, today)}"
              for e in entries)  # fmt: skip
    emit("\n".join(lines) + "\n", output)
