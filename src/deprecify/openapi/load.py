"""Read an OpenAPI 3.x document from a file or an https URL, in JSON or YAML."""

from __future__ import annotations

import json
import urllib.request
from pathlib import Path
from typing import Any

import yaml

MAX_BYTES = 64_000_000  # Stripe's spec, one of the largest, is about 7 MB
_LOADER = getattr(yaml, "CSafeLoader", yaml.SafeLoader)  # the C loader is much faster


class SpecError(ValueError):
    """The document can't be read, or isn't OpenAPI 3."""


def _read(source: str) -> str:
    if source.startswith("http://"):
        raise SpecError(f"{source}: use an https:// URL")
    if source.startswith("https://"):
        request = urllib.request.Request(source, headers={"User-Agent": "deprecify-diff"})
        try:
            with urllib.request.urlopen(request, timeout=60) as response:
                data = response.read(MAX_BYTES + 1)
        except OSError as exc:
            raise SpecError(f"{source}: {exc}") from exc
    else:
        path = Path(source)
        if not path.is_file():
            raise SpecError(f"{source}: no such file")
        data = path.read_bytes()
    if len(data) > MAX_BYTES:
        raise SpecError(f"{source}: larger than {MAX_BYTES // 1_000_000} MB")
    return data.decode("utf-8-sig", errors="replace")


def load_spec(source: str) -> dict[str, Any]:
    """The parsed document. Raises SpecError with a message naming `source`."""
    text = _read(source)
    try:
        document = json.loads(text)
    except ValueError:
        try:
            document = yaml.load(text, Loader=_LOADER)  # a safe loader
        except yaml.YAMLError as exc:
            raise SpecError(f"{source}: not valid JSON or YAML ({exc})") from exc
    if not isinstance(document, dict):
        raise SpecError(f"{source}: not an OpenAPI document")
    if "swagger" in document:
        raise SpecError(f"{source}: Swagger 2.0 isn't supported; convert it to OpenAPI 3")
    if not str(document.get("openapi", "")).startswith("3."):
        raise SpecError(f"{source}: no `openapi: 3.x` field, so not an OpenAPI 3 document")
    return document
