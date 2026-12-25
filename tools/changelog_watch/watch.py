"""Fetch every provider's deprecation page, compare its facts with the last run, report.

    uv run python -m tools.changelog_watch.watch --report watch-report.md --broken broken.md

Writes watch/facts/<provider>.json and a Markdown report. The report lists only what can
mean a new deprecation (new model IDs, new API paths and new dates still to come), with a
drafted knowledge-base entry for each new date. Past dates are stored but not reported.
`--broken` lists the pages that couldn't be read, for the workflow to raise as an issue.
Exits 0 even when pages change or can't be read: the report says so.
"""

from __future__ import annotations

import argparse
import json
import os
import time
import urllib.error
import urllib.request
from datetime import date
from pathlib import Path

from deprecify.known_apis import PROVIDER_INFO
from tools.changelog_watch.drafts import draft
from tools.changelog_watch.facts import facts, text_of
from tools.changelog_watch.sources import BY_HAND, source

AGENT = "deprecify-changelog-watch (+https://github.com/Deprecify-Labs/deprecify)"
WAITS = (3, 10)  # seconds before each retry of a page that timed out or failed on the server


def fetch(url: str) -> str:
    for wait in (*WAITS, None):
        try:
            request = urllib.request.Request(url, headers={"User-Agent": AGENT})
            with urllib.request.urlopen(request, timeout=30) as response:
                charset = response.headers.get_content_charset() or "utf-8"
                return response.read().decode(charset, errors="replace")
        except urllib.error.HTTPError as exc:
            if exc.code < 500 or wait is None:
                raise
        except OSError:
            if wait is None:
                raise
        time.sleep(wait)
    raise AssertionError("unreachable")


def readable(body: str) -> str:
    """The text of a page, feed, Markdown or plain-text file: tags dropped, spaces collapsed.
    (Google's plain copies are Markdown with HTML tables inside.)"""
    return text_of(body)


def compare(old: list[str], new: list[str]) -> tuple[list[str], list[str]]:
    """(added, removed) facts."""
    return sorted(set(new) - set(old)), sorted(set(old) - set(new))


def relevant(added: list[str], today: str) -> list[str]:
    """New model IDs and API paths, and new dates that haven't passed yet."""
    return [fact for fact in added if not fact.startswith("date:") or fact[5:] >= today]


def section(names: list[str], page: str, read: str, news: list[str], drafts: list[str]) -> str:
    titles = ", ".join(f"{PROVIDER_INFO[name].title} (`{name}`)" for name in names)
    shown = ", ".join(f"`{fact}`" for fact in news[:80])
    more = f" and {len(news) - 80} more" if len(news) > 80 else ""
    via = f" (read from <{read}>)" if read != page else ""
    text = f"### {titles}\n\n<{page}>{via}\n\nNew: {shown}{more}\n"
    if drafts:
        text += "\n<details><summary>Drafted entries: check every line</summary>\n\n"
        text += "\n\n".join(drafts) + "\n\n</details>\n"
    return text


def pages(only: str | None) -> dict[str, list[str]]:
    """Each source to read, once, with the providers it covers."""
    found: dict[str, list[str]] = {}
    for name, provider in sorted(PROVIDER_INFO.items()):
        wanted = not only or only in name
        if provider.changelog.startswith("https://") and wanted and name not in BY_HAND:
            found.setdefault(source(name, provider.changelog), []).append(name)
    return found


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--state", type=Path, default=Path("watch/facts"))
    parser.add_argument("--report", type=Path, default=Path("watch-report.md"))
    parser.add_argument("--broken", type=Path, help="Write the pages that couldn't be read here.")
    parser.add_argument("--only", help="Only providers whose name contains this text.")
    args = parser.parse_args(argv)
    args.state.mkdir(parents=True, exist_ok=True)
    changed, broken, today = [], [], date.today().isoformat()
    for read, names in pages(args.only).items():
        page = PROVIDER_INFO[names[0]].changelog
        try:
            text = readable(fetch(read))
        except (OSError, ValueError) as exc:
            broken.append(f"- `{', '.join(names)}`: <{read}> ({exc.__class__.__name__}: {exc})")
            continue
        new = facts(text)
        if not new:
            broken.append(f"- `{', '.join(names)}`: <{read}> has no dates, model IDs or paths")
            continue
        news: set[str] = set()
        for name in names:
            path = args.state / f"{name}.json"
            old = json.loads(path.read_text(encoding="utf-8"))["facts"] if path.exists() else []
            added, removed = compare(old, new)
            if added or removed:
                path.write_text(
                    json.dumps({"url": read, "facts": new}, indent=1) + "\n", encoding="utf-8"
                )
            news |= set(relevant(added, today))
        if news:
            found = sorted(news)
            changed.append(section(names, page, read, found, draft(names[0], page, text, found)))
    report = ["# New facts on providers' deprecation pages", ""]
    report += changed or ["Nothing new since the last run.", ""]
    if broken:
        report += ["## Pages that couldn't be read", "", *broken, ""]
    report += ["## Checked by hand", "", "No program-readable copy exists for these:", ""]
    report += [
        f"- `{name}`: <{PROVIDER_INFO[name].changelog}> ({why})" for name, why in BY_HAND.items()
    ]
    args.report.write_text("\n".join(report) + "\n", encoding="utf-8")
    if args.broken:
        args.broken.write_text("\n".join(broken) + ("\n" if broken else ""), encoding="utf-8")
    if output := os.environ.get("GITHUB_OUTPUT"):  # lets the workflow skip quiet days
        with open(output, "a", encoding="utf-8") as handle:
            handle.write(f"changed={len(changed)}\nbroken={len(broken)}\n")
    print(f"{len(changed)} with news, {len(broken)} unreadable: {args.report}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
