"""Every knowledge-base entry is checked against real code, using the real scanner.

Each entry's examples must be found, its `safe` code must not be, and every model
ID it lists must be found as a string literal.
"""

from datetime import date
from pathlib import Path

import pytest

from deprecify.deprecations import KnowledgeBaseError, check, load
from deprecify.deprecations.model import Deprecation
from deprecify.known_apis import KNOWN_APIS, MAVEN, NPM, PYPI

KB = load()
TODAY = date(2026, 12, 13)
FILE = {PYPI: "example.py", NPM: "example.ts", MAVEN: "Example.java"}


def _finding(folder: Path, files: dict[str, str], entry: Deprecation):
    folder.mkdir(parents=True, exist_ok=True)
    for name, code in files.items():
        (folder / name).write_text(code, encoding="utf-8")
    report = check(folder, knowledge_base=KB, as_of=TODAY)
    return next((f for f in report.findings if f.deprecation.id == entry.id), None)


def _ids(entries):
    return [e.id for e in entries]


CODE = [e for e in KB.entries if e.symbols or e.sdks]
SAFE = [e for e in KB.entries if e.safe]
MODELS = [e for e in KB.entries if e.models]


def test_knowledge_base_is_not_empty():
    assert len(KB.entries) > 100
    assert len({e.provider for e in KB.entries}) >= 15


@pytest.mark.parametrize("entry", CODE, ids=_ids(CODE))
def test_examples_are_found(entry: Deprecation, tmp_path: Path):
    needed = {eco for eco in entry.symbols if eco != "http"} | set(entry.sdks)
    assert needed <= set(entry.examples), f"add examples for {sorted(needed - set(entry.examples))}"
    assert entry.examples, "every entry that matches code needs an example"
    for ecosystem, code in entry.examples.items():
        found = _finding(tmp_path / ecosystem, {FILE[ecosystem]: code}, entry)
        assert found is not None, f"{ecosystem} example not found"
        assert ecosystem in found.ecosystems


@pytest.mark.parametrize("entry", SAFE, ids=_ids(SAFE))
def test_safe_code_is_not_flagged(entry: Deprecation, tmp_path: Path):
    for ecosystem, code in entry.safe.items():
        assert _finding(tmp_path / ecosystem, {FILE[ecosystem]: code}, entry) is None, ecosystem


@pytest.mark.parametrize("entry", MODELS, ids=_ids(MODELS))
def test_every_model_id_is_found(entry: Deprecation, tmp_path: Path):
    module = next(
        a.import_name for a in KNOWN_APIS if a.provider == entry.provider and a.ecosystem == PYPI
    )
    code = f"import {module}\n" + "".join(f'M{n} = "{m}"\n' for n, m in enumerate(entry.models))
    found = _finding(tmp_path, {"models.py": code}, entry)
    assert found is not None
    assert {site.symbol for site in found.sites if site.kind == "literal"} == set(entry.models)


def test_sources_are_https_and_dates_are_ordered():
    for entry in KB.entries:
        assert entry.source.startswith("https://"), entry.id
        if entry.announced and entry.sunset:
            assert entry.announced <= entry.sunset, entry.id
        assert entry.kind in ("shutdown", "removal", "end-of-support", "deprecation"), entry.id


def test_a_model_id_belongs_to_one_provider():
    owners: dict[str, set[str]] = {}
    for entry in KB.entries:
        for model in entry.models:
            owners.setdefault(model, set()).add(entry.provider)
    assert {m: p for m, p in owners.items() if len(p) > 1} == {}


CHOICES = [(entry.id, old) for entry in KB.entries for old in entry.options]


@pytest.mark.parametrize(("entry", "old"), CHOICES, ids=[old for _, old in CHOICES])
def test_there_is_a_model_in_use_to_choose(entry, old):
    """Every retired model with several named replacements leads to at least one that still runs."""
    choices = KB.choices(old)
    assert choices and not set(choices) & set(KB.models), choices
    assert KB.final(old) is None  # one named replacement needs no choice


ENTRY = """provider = "openai"

[[deprecation]]
id = "x-1"
title = "old-a goes"
kind = "shutdown"
sunset = 2026-01-01
replacement = "Use new-a or new-b."
source = "https://example.com/x"
models = ["old-a"]

[deprecation.options]
"{old}" = ["{new}"]
"""


@pytest.mark.parametrize(("old", "new", "wrong"), [
    ("old-a", "new-a", ""), ("old-b", "new-a", "old-b"), ("old-a", "new-c", "isn't in replacement"),
    ("old-a", "old-a", "isn't in replacement"),
])  # fmt: skip
def test_a_choice_must_be_named_by_the_provider(tmp_path, old, new, wrong):
    (tmp_path / "x.toml").write_text(ENTRY.format(old=old, new=new), encoding="utf-8")
    if not wrong:
        assert load([tmp_path]).choices("old-a") == ["new-a"]
        return
    with pytest.raises(KnowledgeBaseError, match=wrong):
        load([tmp_path])
