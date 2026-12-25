"""Audit the Explore page's public repositories and write their reports for the website.

Each repository is pinned to a commit in tools/explore.toml. This fetches that commit alone (no
history), runs the same audit as `deprecify audit`, and writes website/public/explore/<name>.json,
which the dashboard on the website opens, and the cards in website/src/content/explore.json.

What is never written: weaknesses in a project's own code, secret keys, lines of code, and a verdict
on a licence, since only the project knows who uses its app. `public()` takes them out.

    uv run python tools/explore.py            # audit the pinned commits
    uv run python tools/explore.py --latest   # move each pin to the newest commit first
"""

from __future__ import annotations

import argparse
import json
import subprocess
import tempfile
import time
import tomllib
from collections import Counter
from pathlib import Path

from deprecify.audit import audit, saved
from deprecify.audit.history import changes
from deprecify.audit.problem import CODE, LICENCE
from deprecify.audit.report import to_dict
from deprecify.audit.result import Audit

ROOT = Path(__file__).resolve().parent.parent
LIST = ROOT / "tools/explore.toml"
OUT = ROOT / "website/public/explore"
CARDS = ROOT / "website/src/content/explore.json"
PRIVATE = {CODE, LICENCE}


def git(*args: str, cwd: Path | None = None, tries: int = 1) -> str:
    """Run git; network commands get a few tries, since GitHub sometimes drops a connection."""
    for attempt in range(1, tries + 1):
        done = subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True,
                              encoding="utf-8", errors="replace")  # fmt: skip
        if done.returncode == 0:
            return done.stdout
        if attempt < tries:
            time.sleep(5 * attempt)
    raise SystemExit(f"git {' '.join(args)} failed: {done.stderr.strip()}")


def latest(repo: str) -> str:
    return git("ls-remote", f"https://github.com/{repo}.git", "HEAD", tries=3).split()[0]


def fetch(repo: str, commit: str, into: Path) -> str:
    """Check out one commit, without history. Returns its commit date (ISO 8601)."""
    git("init", "-q", str(into))
    git("remote", "add", "origin", f"https://github.com/{repo}.git", cwd=into)
    git("fetch", "-q", "--depth", "1", "origin", commit, cwd=into, tries=3)
    git("-c", "advice.detachedHead=false", "checkout", "-q", "FETCH_HEAD", cwd=into)
    return git("show", "-s", "--format=%cI", "HEAD", cwd=into).strip()


def earlier(old: dict) -> dict:
    """The day that an earlier report was made, as History keeps it."""
    keep = ("title", "severity", "kind", "cost", "subject")
    about = {
        p["id"]: {k: p[k] for k in keep} | {"notices": [n["id"] for n in p["notices"]]}
        for p in old["problems"]
    }
    return {
        "date": old["as_of"], "score": old["score"]["now"], "checked": old["checked"],
        "problems": about,
    }  # fmt: skip


def days(result: Audit, old: dict | None) -> list[dict]:
    """Every week's score, from the report before this one, and what changed since then."""
    today = saved.day(result.problems, result.check.as_of, result.checked)
    if not old:
        return changes([today])
    before = [day for day in old["days"] if day["date"] != today["date"]]
    if old["as_of"] == today["date"]:  # made again on the same day: nothing to compare with
        return [*before, old["days"][-1]] if old["days"] else changes([today])
    return [*before, changes([earlier(old), today])[-1]]


def public(result: Audit, entry: dict, old: dict | None) -> dict:
    """The report without anything that isn't public already."""
    result.problems = [p for p in result.problems if p.kind not in PRIVATE]
    result.ignored = []
    result.checked = tuple(kind for kind in result.checked if kind not in PRIVATE)
    result.days = []
    result.choices.licences.own.clear()  # what the project decided for itself
    told = to_dict(result)
    told["repo"] |= {"name": entry["repo"], "branch": "", "commit": entry["commit"]}
    told["public"] = True
    told["days"] = days(result, old)
    for asks in told["licences"]["asks"].values():
        for name in ("must", "result", "rule"):
            asks.pop(name)
    for row in told["packages"]:
        row.pop("result", None)
        if row.get("health") == "licence":
            row["health"] = row.get("step", "")
    return told


def card(entry: dict, told: dict, committed: str) -> dict:
    """What the Explore page shows about a project."""
    problems = told["problems"]
    ahead = sorted(p["due"] for p in problems if p["due"] and p["due"] >= told["as_of"])
    last = told["days"][-1]
    since = told["days"][-2] if len(told["days"]) > 1 else None
    return {
        "repo": entry["repo"], "slug": slug(entry["repo"]), "about": entry["about"],
        "archived": entry.get("archived", False), "commit": entry["commit"],
        "committed": committed, "scanned": told["as_of"], "files": told["read"]["files"],
        "languages": told["read"]["languages"], "score": told["score"]["now"],
        "problems": len(problems), "own": sum(p["part"] == "code" for p in problems),
        "severities": dict(Counter(p["severity"] for p in problems)),
        "kinds": dict(Counter(p["kind"] for p in problems)),
        "next": ahead[0] if ahead else None,
        "since": {"date": since["date"], "score": since["score"], "new": last["new_count"],
                  "gone": last["gone_count"]} if since else None,
    }  # fmt: skip


def slug(repo: str) -> str:
    return repo.replace("/", "--").lower()


def lines(told: dict) -> str:
    """JSON with one line for each problem and package, so a week's change is easy to read."""

    def text(value) -> str:
        return json.dumps(value, ensure_ascii=False, separators=(",", ":"))

    parts = []
    for name, value in told.items():
        rows = value if isinstance(value, list) else None
        body = "[\n" + ",\n".join(map(text, rows)) + "\n]" if rows else text(value)
        parts.append(f"{text(name)}:{body}")
    return "{\n" + ",\n".join(parts) + "\n}\n"


def read(path: Path) -> dict | None:
    """An earlier report; None when there is none, or it was made before version 2."""
    if not path.exists():
        return None
    old = json.loads(path.read_text(encoding="utf-8"))
    return old if "problems" in old else None


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--latest", action="store_true", help="move each pin to the newest commit")
    parser.add_argument("--only", action="append", default=[], help="audit only this repository")
    args = parser.parse_args()
    repos = tomllib.loads(LIST.read_text(encoding="utf-8"))["repo"]
    if args.latest:
        text = LIST.read_text(encoding="utf-8")
        for entry in repos:
            new = latest(entry["repo"])
            text = text.replace(f'commit = "{entry["commit"]}"', f'commit = "{new}"')
            entry["commit"] = new
        LIST.write_text(text, encoding="utf-8")
    OUT.mkdir(parents=True, exist_ok=True)
    known = json.loads(CARDS.read_text(encoding="utf-8")) if CARDS.exists() else []
    cards = {one["repo"]: one for one in known}
    for entry in repos:
        if args.only and entry["repo"] not in args.only:
            continue
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp).resolve() / "code"
            folder.mkdir()
            committed = fetch(entry["repo"], entry["commit"], folder)
            result = audit(folder, remember=False)
        if not result.security.made:
            raise SystemExit(f"The security list couldn't be read. {result.security.note}")
        target = OUT / f"{slug(entry['repo'])}.json"
        told = public(result, entry, read(target))
        target.write_text(lines(told), encoding="utf-8")
        cards[entry["repo"]] = card(entry, told, committed)
        print(f"{entry['repo']}: {told['score']['now']} of 100, {len(told['problems'])} problems")
    listed = [cards[entry["repo"]] for entry in repos if entry["repo"] in cards]
    CARDS.write_text(json.dumps(listed, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
