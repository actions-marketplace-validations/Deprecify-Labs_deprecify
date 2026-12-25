"""Make website/public/example.json: the example project that the website's dashboard opens.

    uv run python tools/example/make.py                # needs Docker, for the example's own tests
    uv run python tools/example/make.py --folder DIR   # only write the project to DIR/support-bot

The project comes from project.toml. Its code, its company and its key are made up. Its packages,
their security problems, their licences and every date are real. So are its fixes: each one is made
and tested here, by the same code as in `deprecify ui`, and saved with the report.
"""

from __future__ import annotations

import argparse
import json
import random
import string
import subprocess
import tempfile
import tomllib
from dataclasses import asdict, replace
from datetime import date, timedelta
from pathlib import Path

from deprecify.audit import Audit, audit, saved, to_dict
from deprecify.audit.problem import Problem
from deprecify.compare import compare
from deprecify.fix.job import Job
from deprecify.fix.view import view
from deprecify.output.audit_html import _code
from deprecify.verify import cache

HERE = Path(__file__).resolve().parent
OUT = HERE.parent.parent / "website/public/example.json"
KEY = "<STRIPE KEY>"
WEEKS = 52


def project() -> dict:
    return tomllib.loads((HERE / "project.toml").read_text(encoding="utf-8"))


def made_up_key() -> str:
    """A key in the shape of a real one. It is made here, so no file of ours looks like a leak."""
    dice, letters = random.Random(7), string.ascii_letters + string.digits
    return "sk_" + "live_" + "".join(dice.choice(letters) for _ in range(99))


def write(about: dict, into: Path) -> Path:
    """The project in a folder of its own, with lockfiles from the day it says, in Git."""
    root = into / about["name"]
    for name, text in about["files"].items():
        file = root / name
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(text.lstrip("\n").replace(KEY, made_up_key()), encoding="utf-8")

    def run(*command: str, folder: Path = root) -> None:
        subprocess.run(command, cwd=folder, check=True, stdout=subprocess.DEVNULL)

    then = about["packages_from"]
    run("uv", "lock", "-q", "--exclude-newer", then)
    run("npm", "install", "--package-lock-only", "--ignore-scripts", "--silent",
        "--before", then, folder=root / "web")  # fmt: skip
    run("git", "init", "-q", "-b", "main")
    run("git", "add", "-A")
    run("git", "-c", "user.name=Support bot", "-c", "user.email=bot@support-bot.example",
        "-c", "commit.gpgsign=false", "commit", "-q", "-m", "Support bot 1.4.0")  # fmt: skip
    return root


def _known(problem: Problem, on: date, came: dict[str, int], today: date) -> Problem | None:
    """The problem as it was `on` that day: without the notices that came later."""
    days = next((n for start, n in came.items() if problem.id.startswith(start)), None)
    if days is not None and on < today - timedelta(days=days):
        return None
    if not problem.notices:
        return problem
    public = [n for n in problem.notices if not n["date"] or n["date"] <= on.isoformat()]
    severity = public[0]["severity"] or "medium" if public else ""
    return replace(problem, notices=public, severity=severity) if public else None


def days(root: Path, about: dict, today: Audit) -> list[dict]:
    """A year of saved scans, one a week, from what was public on each of its days."""
    last, entries = today.check.as_of, []
    for back in range(7 * WEEKS, -1, -7):
        on = last - timedelta(days=back)
        found = audit(root, as_of=on, remember=False) if back else today
        known = [_known(p, on, about["came"], last) for p in found.problems]
        fixed = [Problem(**one["problem"], subject="", why="") for one in about["went"]
                 if one["went"] < back <= one["came"]]  # fmt: skip
        entries.append(saved.day([p for p in known if p] + fixed, on, today.checked))
    return entries


def steps(problems: list[Problem]) -> list[list[Problem]]:
    """What the page can start: every fix alone, and the steps of the Fix plan (plan.js)."""
    ready = [p for p in problems if p.fixable]
    failing = [
        p
        for p in problems
        if p.when == "Remove it" or (p.kind == "shutdown" and p.severity == "critical")
    ]
    quick = [p for p in problems if p not in failing and p.fixable and p.breaks == 0]
    together = [[p for p in step if p.fixable] for step in (failing, quick)]
    return [[p] for p in ready] + [step for step in together if len(step) > 1]


def fix(root: Path, problems: list[Problem]) -> dict:
    """One fix from the click to the saved branch. `save` is what saving it answers."""
    picked = {old: new[0] for p in problems for old, new in p.options.items()}
    job = Job(root, problems, picked, (), cache.docker)
    try:
        job.run()
        told = view(job)
        if job.state == "ready" and job.made.report.changes:
            told["save"] = job.save()
        return told
    finally:
        job.discard()


def comparison(found: Audit, problem: Problem) -> dict:
    have, to = next(iter(problem.upgrade.items()))
    about = problem.package
    said = compare(found.stock.root, found.stock.usage, about["ecosystem"], about["name"], have, to)
    return {**asdict(said), "lines": said.lines}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--folder", type=Path, help="only write the project into this folder")
    args = parser.parse_args()
    about = project()
    if args.folder:
        print(write(about, args.folder.resolve()))
        return
    with tempfile.TemporaryDirectory() as tmp:
        root = write(about, Path(tmp).resolve())
        found = audit(root, remember=False)
        if not found.security.made or not found.stock.whole:
            raise SystemExit("The security list or a registry couldn't be read, so nothing changed")
        found.days = days(root, about, found)
        told = to_dict(found) | {"example": True}
        told["code"] = _code(root, told["problems"])
        told["compared"] = {p.id: comparison(found, p) for p in found.problems if p.upgrade}
        told["fixes"] = {}
        for problems in steps(found.problems):
            ids = " ".join(p.id for p in problems)
            told["fixes"][ids] = made = fix(root, problems)
            print(f"{made['state']}, {made['tests']['state']}: {ids[:90]}", flush=True)
        text = json.dumps(told, ensure_ascii=False, separators=(",", ":"))
        if made_up_key() in text or tmp in text:
            raise SystemExit("The key or a folder of this computer is in it, so it isn't written")
    OUT.write_text(text + "\n", encoding="utf-8")
    print(f"{OUT.name}: {len(text) // 1000} KB, score {told['score']['now']}")


if __name__ == "__main__":
    main()
