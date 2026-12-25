"""Use an installed copy of Deprecify the way a person would, on any OS.

    python tools/smoke_install.py PATH-TO-deprecify --installer pip|pipx|uv [--without-extras]

CI installs the built wheel with pip, pipx and uv tool on Linux, macOS and Windows, then
runs this against the command that install put on disk. It checks what the test suite,
which runs from the repository, can't: that the wheel carries every file it needs (the
knowledge base, the tables of the audit, the dashboard's page and scripts), that the command
starts, and that output piped to a file is UTF-8. --without-extras also checks that the MCP
server, with its extra missing, names the right installer and the command that adds it.
"""

from __future__ import annotations

import argparse
import json
import queue
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
APP = ROOT / "tests" / "recipes" / "openai-python-v1" / "chat-app" / "before"
TEXT = {"text": True, "encoding": "utf-8", "errors": "strict", "timeout": 120}
FIXED = {"pip": "-m pip install", "pipx": "pipx install --force", "uv": "uv tool install"}


def run(exe: str, *args: str, ok: tuple[int, ...] = (0,)) -> subprocess.CompletedProcess:
    done = subprocess.run([exe, *args], capture_output=True, check=False, **TEXT)
    if done.returncode not in ok:
        sys.exit(f"`deprecify {' '.join(args)}` exited {done.returncode}:\n{done.stderr}")
    return done


def check_and_fix(exe: str, work: Path) -> None:
    print(run(exe, "--version").stdout.strip())
    report = json.loads(run(exe, "check", str(work), "--format", "json", ok=(0, 1)).stdout)
    assert report["findings"], "no findings in the sample app"
    files = {site["file"] for found in report["findings"] for site in found["sites"]}
    assert "tests/test_app.py" in files, files  # forward slashes on every OS
    text = run(exe, "check", str(work), ok=(0, 1)).stdout  # strict UTF-8: piped, not a console
    assert "deprecations" in text, text[:300]
    before = (work / "app.py").read_bytes()
    run(exe, "migrate", str(work), "--apply", ok=(0, 1))
    assert (work / "app.py").read_bytes() != before, "migrate --apply changed nothing"
    print(f"check: {len(report['findings'])} findings; migrate --apply rewrote app.py")


def audit(exe: str, work: Path) -> None:
    """Everything at once, offline, and as one page."""
    found = json.loads(run(exe, "audit", str(work), "--offline", "--format", "json").stdout)
    assert found["problems"], "the audit found nothing in the sample app"
    page = work.parent / "report.html"
    run(exe, "audit", str(work), "--offline", "--format", "html", "-o", str(page))
    assert "<html" in page.read_text(encoding="utf-8")[:200].lower(), "the report isn't a page"
    print(f"audit: {len(found['problems'])} problems, a score of {found['score']['now']}")


def without_extras(exe: str, installer: str) -> None:
    said = run(exe, "mcp", ok=(1, 2)).stderr
    assert f"installed with {installer})" in said and FIXED[installer] in said, said
    print(f"mcp without its extra says how to add it with {installer}:", said.splitlines()[-1])


def _lines(stream, into: queue.Queue) -> None:
    for line in stream:
        into.put(line)


def get(url: str, token: str | None = None) -> bytes:
    request = urllib.request.Request(url)
    if token:
        request.add_header("Authorization", f"Bearer {token}")
    with urllib.request.urlopen(request, timeout=5) as response:  # our own server
        return response.read()


def dashboard(exe: str, work: Path) -> None:
    server = subprocess.Popen(
        [exe, "ui", str(work), "--port", "0", "--no-browser"],
        stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True, encoding="utf-8",
    )  # fmt: skip
    said: queue.Queue = queue.Queue()
    threading.Thread(target=_lines, args=(server.stderr, said), daemon=True).start()
    try:
        url, heard, deadline = "", [], time.monotonic() + 60
        while not url:
            if server.poll() is not None or time.monotonic() > deadline:
                time.sleep(0.5)  # let the last lines arrive
                heard += [said.get_nowait() for _ in range(said.qsize())]
                sys.exit("the dashboard didn't start:\n" + "".join(heard))
            try:
                heard.append(line := said.get(timeout=1))
            except queue.Empty:
                continue
            url = line.split("dashboard: ", 1)[1].strip() if "dashboard: http" in line else ""
        base, token = url.split("#token=")
        page = get(base)
        assert b"app.js" in page, page[:300]
        for asset in (
            "app.js",
            "pages/overview.js",
            "app.css",
            "theme.css",
            "fonts/funnel-sans.woff2",
        ):
            assert get(f"{base}assets/{asset}"), asset
        deadline = time.monotonic() + 60
        while True:
            try:
                report = json.loads(get(base + "api/report", token))
                if report.get("services"):
                    break
            except OSError:
                pass  # still starting
            if time.monotonic() > deadline:
                sys.exit("the dashboard never served a report")
            time.sleep(0.5)
        print(f"dashboard: page, scripts and a score of {report['score']['now']} at {base}")
    finally:
        server.terminate()
        server.wait(timeout=30)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("exe")
    parser.add_argument("--installer", choices=FIXED, required=True)
    parser.add_argument("--without-extras", action="store_true")
    args = parser.parse_args()
    exe = shutil.which(args.exe) or args.exe
    with tempfile.TemporaryDirectory() as temp:
        work = Path(temp) / "app"
        shutil.copytree(APP, work)
        if args.without_extras:
            without_extras(exe, args.installer)
        dashboard(exe, work)
        audit(exe, work)
        check_and_fix(exe, work)


if __name__ == "__main__":
    main()
