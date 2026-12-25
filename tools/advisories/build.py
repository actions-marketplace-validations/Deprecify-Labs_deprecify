"""Make the security list from OSV.dev's public data. Runs every night in GitHub Actions
(.github/workflows/advisories.yml), which publishes the result as a release's files.

    python -m tools.advisories.build --out build/advisories [--from folder] [--before latest.json]

It writes advisories-<date>.zip, and latest.json with its name and SHA-256. The licences of the
data ask for credit: NOTICE names the GitHub Advisory Database and the PyPI Advisory Database
(CC BY 4.0), and OpenSSF's Malicious Packages (Apache 2.0).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import sys
import tempfile
import urllib.request
import zipfile
from concurrent.futures import ProcessPoolExecutor
from datetime import UTC, datetime
from pathlib import Path

from deprecify.advisories.data import FORMAT
from tools.advisories.osv import read

REGISTRIES = {"pypi": "PyPI", "npm": "npm", "maven": "Maven"}
SOURCE = "https://storage.googleapis.com/osv-vulnerabilities/{}/all.zip"
LOSS = 0.9  # a list that shrinks by more than a tenth in a night is a mistake somewhere


def _download(ecosystem: str, folder: Path) -> None:
    with (
        urllib.request.urlopen(SOURCE.format(REGISTRIES[ecosystem]), timeout=300) as response,
        (folder / f"{ecosystem}.zip").open("wb") as file,
    ):
        shutil.copyfileobj(response, file)


def make(ecosystem: str, folder: Path) -> tuple[str, dict]:
    if not (folder / f"{ecosystem}.zip").exists():
        _download(ecosystem, folder)
    return ecosystem, read(folder / f"{ecosystem}.zip", REGISTRIES[ecosystem], ecosystem)


def counts(lists: dict[str, dict]) -> dict[str, list[int]]:
    return {name: [sum(map(len, data["known"].values())), len(data["harmful"])]
            for name, data in lists.items()}  # fmt: skip


def shrunk(now: dict[str, list[int]], before: dict[str, list[int]]) -> list[str]:
    """What got much smaller since the list from before, in words."""
    return [
        f"{name}: {old} entries before, {new} now"
        for name, numbers in before.items()
        for old, new in zip(numbers, now.get(name, [0, 0]), strict=True)
        if new < old * LOSS
    ]


def write(lists: dict[str, dict], out: Path, made: datetime) -> dict:
    out.mkdir(parents=True, exist_ok=True)
    path = out / f"advisories-{made:%Y-%m-%d-%H%M}.zip"
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as packed:
        for name, data in lists.items():
            body = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
            packed.writestr(zipfile.ZipInfo(f"{name}.json"), body, zipfile.ZIP_DEFLATED, 9)
    about = {
        "format": FORMAT,
        "file": path.name,
        "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        "made": made.isoformat(timespec="seconds"),
        "counts": counts(lists),
    }
    (out / "latest.json").write_text(json.dumps(about, indent=1) + "\n", encoding="utf-8")
    return about


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--from", dest="source", type=Path, help="a folder with OSV's zips")
    parser.add_argument("--before", type=Path, help="the latest.json that is published now")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as scratch, ProcessPoolExecutor() as pool:
        folder = args.source or Path(scratch)
        lists = dict(pool.map(make, REGISTRIES, [folder] * len(REGISTRIES)))
    if args.before and args.before.exists():
        before = json.loads(args.before.read_text(encoding="utf-8"))["counts"]
        if lost := shrunk(counts(lists), before):
            print("not published, because it shrank:", *lost, sep="\n  ", file=sys.stderr)
            return 1
    about = write(lists, args.out, datetime.now(UTC))
    size = (args.out / about["file"]).stat().st_size
    print(f"{about['file']}: {size / 1e6:.1f} MB, {about['counts']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
