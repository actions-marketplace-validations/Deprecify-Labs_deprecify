# /// script
# dependencies = ["playwright", "pillow"]
# ///
"""Take the pictures of version 2: the dashboard on the example project (tools/example), and the
website's Explore page. They go to website/public/shots/, where the website, the README and the
guide all find them. Google Chrome takes them, twice as sharp as they are shown. Run:

    uv run tools/dashboard_images.py [name ...]

`explore` shows the website as it was last built, so run `npm run build` in website/ first.
"""

from __future__ import annotations

import io
import os
import secrets
import subprocess
import sys
import time
import urllib.request
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from urllib.parse import quote

from PIL import Image
from playwright.sync_api import Page, Playwright, sync_playwright

ROOT = Path(__file__).resolve().parent.parent
REPORT = ROOT / "website/public/example.json"
SHOTS = ROOT / "website/public/shots"
PHONE, WIDE, BESIDE, HALF = (390, 640), (1280, 760), (1180, 760), (960, 640)

# name: (page, window, what to click first). The website has each for a wide window and a phone.
PICTURES = {
    "overview": ("overview", WIDE, None),
    "shutdown": ("problems/shutdown:openai-models-2027-01-14", BESIDE, "Shutdown"),
    "security": ("problems/security:npm:axios", BESIDE, "Security"),
    "code": ("problems/code:sql:support_bot/web.py", BESIDE, "Your code"),
    "outdated": ("problems/outdated:pypi:openai", BESIDE, "Outdated"),
    "licence": ("problems/licence:AGPL-3.0", BESIDE, "Licence"),
    "unused": ("problems/unused:npm:moment", BESIDE, "Unused"),
    "fix": ("fix/shutdown:openai-python-v1-module-api", WIDE, None),
    "packages": ("packages/chart", HALF, None),
    "graph": ("packages/graph/pypi:requests", HALF, None),
    "licences": ("licences", HALF, None),
    "map": ("map", HALF, None),
    "plan": ("plan", HALF, None),
    "history": ("history", HALF, "1 year"),
}
# Only in the README and the guide, and only wide.
NIGHT, EXPLORE = "night", "explore"


@contextmanager
def running(command: list[str], port: int, **more) -> Iterator[str]:
    """A server for as long as the pictures take."""
    server, address = subprocess.Popen(command, stdout=subprocess.DEVNULL, **more), ""
    try:
        while not address:
            try:
                urllib.request.urlopen(f"http://127.0.0.1:{port}/", timeout=1).close()
                address = f"http://127.0.0.1:{port}/"
            except OSError:
                if server.poll() is not None:
                    sys.exit(f"{' '.join(command)} stopped")
                time.sleep(0.2)
        yield address
    finally:
        server.terminate()


@contextmanager
def window(play: Playwright, size: tuple[int, int]) -> Iterator[Page]:
    browser = play.chromium.launch(channel="chrome")  # a new one each time: a long one can close
    try:
        yield browser.new_page(
            viewport={"width": size[0], "height": size[1]}, device_scale_factor=2
        )
    finally:
        browser.close()


def save(page: Page, name: str) -> None:
    page.evaluate("document.activeElement?.blur()")
    page.wait_for_timeout(700)
    picture, out = Image.open(io.BytesIO(page.screenshot())), SHOTS / f"{name}.webp"
    picture.convert("RGB").save(out, "WEBP", quality=82, method=6)
    print(out.relative_to(ROOT).as_posix(), f"{out.stat().st_size // 1000} KB")


def dashboard(page: Page, start: str, route: str, click: str | None) -> None:
    page.goto(start)
    page.wait_for_selector("main .page, main .split")
    name, _, part = route.partition("/")
    if click:  # on the list itself: on a phone, an open problem covers its buttons
        page.evaluate(f"location.hash = '#/{name}'")
        page.wait_for_timeout(150)
        page.get_by_role("button", name=click, exact=True).first.click()
    page.evaluate("to => { location.hash = to }", f"#/{name}/{quote(part, safe='/')}".rstrip("/"))


def main() -> None:
    asked, password = set(sys.argv[1:]), secrets.token_urlsafe(24)
    wanted = asked or {*PICTURES, NIGHT, EXPLORE}
    SHOTS.mkdir(parents=True, exist_ok=True)
    ui = ["uv", "run", "-q", "deprecify", "ui", str(REPORT), "--no-browser", "--port", "8798"]
    with sync_playwright() as play:
        with running(
            ui, 8798, cwd=ROOT, env=os.environ | {"DEPRECIFY_UI_PASSWORD": password}
        ) as at:
            start = f"{at}#token={password}"
            for name, (route, size, click) in PICTURES.items():
                if name in wanted:
                    for shape, called in ((size, name), (PHONE, f"{name}-phone")):
                        with window(play, shape) as page:
                            dashboard(page, start, route, click)
                            save(page, called)
            if NIGHT in wanted:
                with window(play, HALF) as page:
                    dashboard(page, start, "overview", None)
                    page.evaluate("document.documentElement.dataset.theme = 'dark'")  # as Settings
                    save(page, NIGHT)
        if EXPLORE in wanted:
            preview = ["npm", "run", "preview", "--", "--port", "8797"]
            with running(preview, 8797, cwd=ROOT / "website") as at, window(play, WIDE) as page:
                page.goto(f"{at}explore")
                page.get_by_label("Sort by").select_option("score")
                save(page, EXPLORE)


if __name__ == "__main__":
    main()
