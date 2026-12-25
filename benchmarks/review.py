"""Turn benchmark reports into review sheets (run benchmarks/run.py first).

    uv run python benchmarks/review.py --workdir ~/deprecify-bench imports
    uv run python benchmarks/review.py --workdir ~/deprecify-bench sample
    uv run python benchmarks/review.py --workdir ~/deprecify-bench candidates

imports     Finds SDK import statements with plain regular expressions, which
            don't share code with the scanner, and lists where the two disagree.
sample      A random sample of recorded uses (fixed seed), with each source line,
            for a reviewer to mark correct or wrong: this measures precision.
candidates  Lines in SDK-importing files that the scanner did not record but that
            look like SDK calls, for a reviewer to mark as missed or not: this
            finds false negatives for recall.

Sheets are written as CSV to WORKDIR/review. Fill in the `verdict` column.
"""

from __future__ import annotations

import argparse
import csv
import json
import random
import re
from collections import Counter, defaultdict
from pathlib import Path

from deprecify.known_apis import match_import, match_java, match_npm_import

LANGUAGE = {
    ".py": "Python",
    ".js": "JavaScript",
    ".jsx": "JavaScript",
    ".mjs": "JavaScript",
    ".cjs": "JavaScript",
    ".ts": "TypeScript",
    ".tsx": "TypeScript",
    ".mts": "TypeScript",
    ".cts": "TypeScript",
    ".java": "Java",
}
SAMPLE_SIZE = {"Python": 100, "JavaScript/TypeScript": 80, "Java": 80}
PER_REPO_CAP = 15
# Method names too common to suggest an SDK call on their own.
GENERIC = {
    "get", "set", "list", "create", "update", "delete", "send", "build", "close", "run",
    "then", "catch", "finally", "map", "filter", "push", "append", "add", "put", "post",
    "json", "text", "data", "id", "name", "type", "value", "items", "keys", "values",
    "toString", "equals", "length", "size", "join", "split", "format", "info", "error",
    "debug", "warn", "log", "print", "write", "read", "open", "builder", "of", "from",
    "content", "message", "messages", "model", "models", "status", "result", "response",
}  # fmt: skip

PY_IMPORT = re.compile(r"^\s*(?:from\s+([\w.]+)\s+import\s+([\w\s,()*]+)|import\s+([\w.\s,]+))")
JS_IMPORT = re.compile(
    r"""(?:\bfrom\s*|\brequire\(\s*|\bimport\(\s*|^\s*import\s+)['"]([^'"]+)['"]"""
)
JAVA_IMPORT = re.compile(r"^\s*import\s+(?:static\s+)?([\w.]+?)(?:\.\*)?\s*;")


def group(language: str) -> str:
    return "JavaScript/TypeScript" if language in ("JavaScript", "TypeScript") else language


def load(workdir: Path) -> list[tuple[str, Path, dict]]:
    out = []
    for path in sorted((workdir / "results").glob("*__*.json")):
        report = json.loads(path.read_text(encoding="utf-8"))
        out.append((report["root"], workdir / "repos" / path.stem, report))
    return out


def lines_of(path: Path) -> list[str]:
    try:
        return path.read_text(encoding="utf-8").splitlines()
    except (OSError, UnicodeDecodeError):
        return []


def python_imports(line: str) -> list:
    """The SDKs that one line of Python imports."""
    match = PY_IMPORT.match(line)
    if not match:
        return []
    module, names, plain = match.groups()
    if plain:  # import openai, stripe as billing
        return [match_import(part.split(" as ")[0].strip()) for part in plain.split(",")]
    inside = (match_import(f"{module}.{name}") for name in re.findall(r"\w+", names))
    return [match_import(module) or next(filter(None, inside), None)]  # from google import genai


def imports_of(path: Path) -> set[str]:
    """The provider of every SDK import that a regular expression can see in a file."""
    found = []
    for line in lines_of(path):
        if path.suffix == ".py":
            found += python_imports(line)
        elif path.suffix == ".java":
            match = JAVA_IMPORT.match(line)
            found += [match_java(match.group(1))] if match else []
        else:
            found += [match_npm_import(name) for name in JS_IMPORT.findall(line)]
    return {api.provider for api in found if api is not None}


def ours(path: Path) -> bool:
    """Whether a file is the project's own source, not a build's output."""
    if path.name.endswith((".d.ts", ".d.mts", ".d.cts")) or ".min." in str(path):
        return False
    return not {"node_modules", "dist", "build", "target", ".venv"} & set(path.parts)


def recorded(report: dict) -> list[tuple[dict, dict]]:
    """Every place in a report, with the API it belongs to."""
    return [(usage, site) for usage in report["apis"] for site in usage["call_sites"]]


def cmd_imports(workdir: Path, out: Path) -> None:
    rows = []
    totals = defaultdict(Counter)  # language -> files with an SDK import: grep, scanner, both
    for repo, root, report in load(workdir):
        scanned = defaultdict(set)  # file -> providers with a recorded import
        for usage, site in recorded(report):
            if site["kind"] == "import":
                scanned[root / site["file"]].add(usage["provider"])
        files = {p for p in root.rglob("*") if p.suffix in LANGUAGE and p.is_file()}
        for path in filter(ours, sorted(files | set(scanned))):
            grep, mine = imports_of(path), scanned.get(path, set())
            seen = totals[group(LANGUAGE[path.suffix])]
            seen.update(grep=bool(grep), scanner=bool(mine), both=bool(grep & mine))
            if grep != mine:
                row = [" ".join(sorted(grep)), " ".join(sorted(mine)), ""]
                rows.append([repo, path.relative_to(root).as_posix(), *row])
    write(out / "imports.csv", ["repo", "file", "grep", "scanner", "verdict"], rows)
    for language, n in sorted(totals.items()):
        print(f"{language}: grep finds SDK imports in {n['grep']} files, "
              f"scanner in {n['scanner']}, both in {n['both']}")  # fmt: skip
    print(f"{len(rows)} files disagree -> {out / 'imports.csv'}")


def cmd_sample(workdir: Path, out: Path, seed: int) -> None:
    pools = defaultdict(list)
    for repo, root, report in load(workdir):
        for usage, site in recorded(report):
            if site["kind"] != "import":
                language = group(LANGUAGE.get(Path(site["file"]).suffix, "Python"))
                pools[language].append((repo, root, usage["provider"], site))
    rows = []
    rng = random.Random(seed)
    for language, pool in sorted(pools.items()):
        rng.shuffle(pool)
        per_repo = Counter()
        picked = []
        for item in pool:
            if per_repo[item[0]] < PER_REPO_CAP:
                per_repo[item[0]] += 1
                picked.append(item)
            if len(picked) == SAMPLE_SIZE.get(language, 50):
                break
        for repo, root, provider, site in picked:
            source = lines_of(root / site["file"])
            text = source[site["line"] - 1].strip() if site["line"] <= len(source) else ""
            row = [language, repo, site["file"], site["line"], provider, site["kind"]]
            rows.append([*row, site["symbol"], text[:160], ""])
        print(f"{language}: {len(pool)} uses recorded, {len(picked)} sampled")
    header = ["language", "repo", "file", "line", "provider", "kind", "symbol", "source", "verdict"]
    write(out / f"uses_{seed}.csv", header, rows)


def vocabulary(reports: list) -> dict[tuple[str, str], set[str]]:
    """The names each SDK is used by in the recorded calls, without the common ones."""
    words = defaultdict(set)
    for _, _, report in reports:
        for usage, site in recorded(report):
            if site["kind"] in ("call", "reference"):
                parts = re.findall(r"[A-Za-z_]\w*", site["symbol"].split(" ")[-1])
                words[usage["provider"], usage["ecosystem"]].update(
                    part for part in parts if part not in GENERIC and len(part) > 3
                )
    return words


def passed_over(path: Path, words: set[str], seen: set[int]) -> list[tuple[int, str]]:
    """Lines that look like a call to one of `words`, and aren't among the recorded ones."""
    pattern = re.compile(rf"\.({'|'.join(sorted(map(re.escape, words)))})\b")
    found = []
    for number, line in enumerate(lines_of(path), 1):
        text = line.strip()
        if number in seen or text.startswith(("#", "//", "*", "import ")):
            continue
        if text.startswith((".", ")", "]")) and seen & set(range(max(number - 20, 0), number)):
            continue  # the next line of a multi-line call that was recorded
        if "(" in line and pattern.search(line):
            found.append((number, text))
    return found


def cmd_candidates(workdir: Path, out: Path) -> None:
    reports = load(workdir)
    known = vocabulary(reports)
    rows = []
    for repo, root, report in reports:
        seen, imported = defaultdict(set), defaultdict(set)
        for usage, site in recorded(report):
            seen[site["file"]].add(site["line"])
            if site["kind"] == "import":
                imported[site["file"]].add((usage["provider"], usage["ecosystem"]))
        for file, keys in sorted(imported.items()):
            words = set().union(*(known[key] for key in keys)) - {"OpenAI", "Stripe"}
            providers = " ".join(sorted(provider for provider, _ in keys))
            for number, text in passed_over(root / file, words, seen[file]) if words else ():
                rows.append([repo, file, number, providers, text[:160], ""])
    header = ["repo", "file", "line", "providers", "source", "verdict"]
    write(out / "passed_over.csv", header, rows)
    print(f"{len(rows)} candidate missed uses -> {out / 'passed_over.csv'}")


def write(path: Path, header: list[str], rows: list[list]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(header)
        writer.writerows(rows)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--workdir", type=Path, required=True)
    parser.add_argument("command", choices=["imports", "sample", "candidates"])
    parser.add_argument("--seed", type=int, default=20261213, help="Sample seed.")
    args = parser.parse_args()
    out = args.workdir / "review"
    if args.command == "sample":
        cmd_sample(args.workdir, out, args.seed)
    else:
        {"imports": cmd_imports, "candidates": cmd_candidates}[args.command](args.workdir, out)


if __name__ == "__main__":
    main()
