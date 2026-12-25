"""Does Deprecify say the same as OSV.dev about known security problems?

    uv run python benchmarks/security.py --packages 200 --seed 1
    uv run python benchmarks/security.py --repo ../some/repository

The first picks packages at random from the list, for each registry, with a version near the edge
of a problem, where mistakes hide. The second takes the packages of a real repository, so it also
finds problems that the list doesn't have. Both ask OSV.dev the same question and print every
answer that differs. This is a check for us: it sends package names to OSV.dev, which
`deprecify audit` never does.

One answer differs on purpose: OSV.dev calls every version of a removed npm package harmful, also
npm's own empty placeholder for it (0.0.1-security), and Deprecify doesn't.
"""

from __future__ import annotations

import argparse
import json
import random
import sys
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from deprecify import advisories
from deprecify.advisories import affecting
from deprecify.packages import read
from deprecify.scanner.files import walk

NAMES = {"pypi": "PyPI", "npm": "npm", "maven": "Maven"}
API = "https://api.osv.dev/v1"
Case = tuple[str, str, str]  # registry, package, version


def ask(path: str, body: dict | None = None) -> dict:
    data = json.dumps(body).encode() if body else None
    headers = {"Content-Type": "application/json", "User-Agent": "deprecify"}
    request = urllib.request.Request(f"{API}/{path}", data=data, headers=headers)
    with urllib.request.urlopen(request, timeout=60) as response:
        return json.load(response)


def theirs(cases: list[Case]) -> list[set[str]]:
    """The IDs that OSV.dev answers with for each case."""

    def some(part: list[Case]) -> list[set[str]]:
        asked = [{"package": {"name": n, "ecosystem": NAMES[e]}, "version": v} for e, n, v in part]
        found = ask("querybatch", {"queries": asked})["results"]
        return [{v["id"] for v in item.get("vulns", [])} for item in found]

    parts = [cases[i : i + 100] for i in range(0, len(cases), 100)]
    with ThreadPoolExecutor(6) as pool:
        return [answer for part in pool.map(some, parts) for answer in part]


def picked(listed: advisories.SecurityList, count: int, seed: int) -> list[Case]:
    choose, cases = random.Random(seed), []
    for ecosystem in NAMES:
        book = listed.book(ecosystem)
        for name in choose.sample(sorted(book.names()), count):
            about = book.about(name)
            edges = {v for a in about for r in a.ranges for v in r} | {
                v for a in about for v in a.versions
            }
            cases.append((ecosystem, name, choose.choice(sorted(edges - {"", "0"}) or ["1.0.0"])))
    return cases


def of_repository(root: Path) -> list[Case]:
    found = read(root, walk(root, ())[1])
    return sorted({(p.ecosystem, p.name, p.version) for p in found.packages
                   if p.version and p.public and p.key not in found.own})  # fmt: skip


def differences(cases: list[Case], listed: advisories.SecurityList) -> int:
    wrong = 0
    for (ecosystem, name, version), said in zip(cases, theirs(cases), strict=True):
        hits = affecting(listed.book(ecosystem).about(name), ecosystem, version)
        ours = {n for a in hits for n in (a.id, a.cve) if n}
        extra = [a.id for a in hits if a.id not in said]
        missed = sorted(said - ours)
        if missed or extra:  # the same problem can have another name: ask for its other ones
            names = {i: {i, *ask(f"vulns/{i}").get("aliases", [])} for i in said}
            missed = [i for i in missed if not names[i] & ours]
            known = set().union(*names.values()) if names else set()
            extra = [a.id for a in hits if a.id in extra and not {a.id, a.cve} & known]
        if missed or extra:
            wrong += 1
            print(f"{ecosystem} {name} {version}: missed {missed or 0}, extra {extra or 0}")
    print(f"{len(cases) - wrong} of {len(cases)} the same as OSV.dev")
    return wrong


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--packages", type=int, default=100, help="how many for each registry")
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument("--repo", type=Path)
    args = parser.parse_args()
    listed = advisories.get()
    if listed.made is None:
        print(listed.note, file=sys.stderr)
        return 2
    cases = of_repository(args.repo.resolve()) if args.repo else picked(
        listed, args.packages, args.seed)  # fmt: skip
    print(f"The list from {listed.made:%d %B %Y}, {len(cases)} packages")
    return 1 if differences(cases, listed) else 0


if __name__ == "__main__":
    sys.exit(main())
