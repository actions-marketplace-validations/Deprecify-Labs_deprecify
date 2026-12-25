"""`audit()`: everything Deprecify can say about a repository, as one list of problems."""

from __future__ import annotations

import os
from collections.abc import Callable, Iterable
from datetime import UTC, date, datetime
from itertools import count
from pathlib import Path

from deprecify import advisories, settings
from deprecify.advisories import SecurityList
from deprecify.audit import codemap, outdated, repo, security, shutdowns, unused, yourcode
from deprecify.audit.choices import read
from deprecify.audit.own_code import Checks
from deprecify.audit.problem import CODE, LICENCE, OUTDATED, SECURITY, SHUTDOWN, UNUSED
from deprecify.audit.result import Audit
from deprecify.audit.stock import take
from deprecify.deprecations import KnowledgeBase, check, load
from deprecify.packages.imports import ImportFinder
from deprecify.registry import web


def security_list(offline: bool) -> SecurityList:
    """The daily list, unless this computer's settings turn the download off."""
    if settings.load().security_list:
        return advisories.get(offline=offline)
    kept = advisories.get(offline=True)
    kept.note = "The daily security list is turned off in Settings."
    return kept


def audit(
    root: str | os.PathLike[str],
    *,
    as_of: date | None = None,
    exclude: Iterable[str] = (),
    extra: Iterable[str | Path] = (),
    knowledge_base: KnowledgeBase | None = None,
    remember: bool = True,
    offline: bool = False,
    get: Callable = web.get,
    say: Callable[[str], None] = lambda step: None,
) -> Audit:
    """Scan `root`. What deprecify.toml skips is skipped, and what it ignores is set apart.
    With `remember`, the result is saved on this computer for History. `offline` asks nobody:
    the security list and the answers from before are used, when there are any. `get` reads a
    page of a registry: tests give their own. `say` hears what it's doing."""
    base = Path(root).resolve()
    choices = read(base)
    known = knowledge_base if knowledge_base is not None else load(extra)
    skip = (*exclude, *choices.skip)
    imports, own = ImportFinder(), Checks()
    read_so_far = count(1)

    def on_source(text: str, file: str, language: str) -> None:
        imports(text, file, language)
        own(text, file, language)
        if (files := next(read_so_far)) % 100 == 0:
            say(f"Reading the files: {files:,} so far")

    report = check(base, as_of=as_of, exclude=skip, knowledge_base=known, on_source=on_source)
    listed = security_list(offline)
    about = repo.describe(base)
    say("Looking for keys in the files")
    mine = own.rest(base, skip, about["url"].split("/")[-2] if about["url"] else "")
    alone = offline or not settings.load().lookups
    stock = take(base, skip, imports, offline=alone, get=get, say=say)
    found = shutdowns.problems(report, known)
    if listed.made:
        found += security.problems(stock, listed, report)
    found += outdated.languages(stock, report.as_of) + outdated.packages(stock, report)
    found += unused.problems(stock) + yourcode.problems(mine)
    kinds = (SHUTDOWN, CODE, *([SECURITY] if listed.made else []))
    if stock.whole:  # else a package that nobody could ask about would look fixed in History
        kinds += (OUTDATED, LICENCE, UNUSED)
    result = Audit(report, about, choices, datetime.now(UTC), stock, found)
    result.security, result.checked = listed, kinds
    result.lines = codemap.with_places(base, own.lines, found)
    result.settle(choices, remember)
    return result
