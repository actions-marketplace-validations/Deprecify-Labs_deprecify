"""Remake the README's hero and diagram (docs/images/) and the picture that a shared link shows
(website/public/og.jpg).

Drawn as HTML with Deprecify's one theme, and photographed by headless Google Chrome. The
dashboard in them is the picture that tools/dashboard_images.py takes, so run that first. Run:

    uv run python tools/brand_images.py [name ...]
"""

from __future__ import annotations

import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
THEME = (ROOT / "src/deprecify/theme/theme.css").as_uri()
LOGO = (ROOT / "docs/brand/deprecify-logo-white.svg").as_uri()
SHOT = (ROOT / "website/public/shots/overview.webp").as_uri()
CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"

STYLE = """
* { margin: 0; box-sizing: border-box; }
html, body { width: var(--w); height: var(--h); overflow: hidden; }
body { position: relative; font-family: var(--text); color: var(--card); }
body.sky { background: linear-gradient(#0b1233, #14266a 34%, #2b56c4 58%, #7f9fe6 76%,
  #ffd0a6 92%, #ff9d63); }
body.plain { background: var(--page); color: var(--ink); }
.sun { position: absolute; border-radius: 50%; background: var(--sun);
  box-shadow: 0 0 90px 24px #ffb76552; }
.words, .shot { position: absolute; }
.shot { border-radius: 12px; box-shadow: 0 0 0 1px #101a3a26, 0 30px 70px -20px #0b1233b3; }
h1 { font: 620 1em/1.02 var(--display); letter-spacing: -.032em; }
p { color: #c9d5fb; line-height: 1.45; }
code { font-family: var(--mono); font-size: .86em; color: var(--card); white-space: nowrap; }
.words img { display: block; }
.words b { display: inline-block; padding: .3em .75em .34em; border-radius: 99px;
  background: #ffffff24; font: 600 1em/1 var(--text); }
.column { position: absolute; top: 40px; display: grid; gap: 10px; align-content: start; }
.column h2 { font: 620 17px/1 var(--display); letter-spacing: -.01em; margin-bottom: 4px; }
.box { padding: 11px 14px 12px; border: 1.5px solid var(--line); border-radius: 10px;
  background: var(--card); }
.box b { display: block; font: 620 15px/1.25 var(--display); }
.box span { display: block; margin-top: 2px; font-size: 13px; line-height: 1.4;
  color: var(--muted); }
.home { padding: 22px 20px; margin: -22px -20px; border-radius: 14px; background: var(--menu);
  color: var(--card); }
.home .box { border-color: transparent; color: var(--ink); }
.home .box { display: grid; grid-template-columns: 26px 1fr; gap: 0 10px; }
.home .box i { grid-row: span 2; font: 640 20px/1.1 var(--display); color: var(--brand); }
.arrow { position: absolute; top: 232px; width: 38px; height: 2px; background: var(--brand); }
.arrow::after { content: ""; position: absolute; right: 0; top: -4px; width: 8px; height: 8px;
  border: solid var(--brand); border-width: 2px 2px 0 0; rotate: 45deg; }
"""

HEAD = "Know what will break your app, and fix it first."


def words(place: str, head: int, sub: int, text: str, logo: int = 0, over: str = "") -> str:
    """The headline, with the logo or a small label such as "Version 2" over it."""
    mark = f'<img src="{LOGO}" height="{logo}" style="margin-bottom:{logo * 0.7:.0f}px">'
    label = f'<b style="margin-bottom:{sub * 0.8:.0f}px;font-size:{sub * 0.88:.0f}px">{over}</b>'
    return (
        f'<div class="words" style="{place}">{mark if logo else ""}{label if over else ""}'
        f'<h1 style="font-size:{head}px">{HEAD}</h1>'
        f'<p style="margin-top:{head * 0.36:.0f}px;font-size:{sub}px">{text}</p></div>'
    )


def sun(x: int, horizon: int, size: int) -> str:
    """A sun that is half down: `x` is its middle."""
    left, top = x - size // 2, horizon - round(size * 0.62)
    return f'<div class="sun" style="left:{left}px;top:{top}px;width:{size}px;height:{size}px">'


def dashboard(x: int, y: int, width: int) -> str:
    return f'<img class="shot" src="{SHOT}" style="left:{x}px;top:{y}px;width:{width}px">'


def box(title: str, text: str, number: int = 0) -> str:
    return (
        f'<div class="box">{f"<i>{number}</i>" if number else ""}<b>{title}</b>'
        f"<span>{text}</span></div>"
    )


FREE = "Free and open source. Your code stays on your computer."

HERO = (
    words("left:44px;top:32px;width:520px", 46, 17, FREE, over="Version 2")
    + sun(640, 246, 230) + "</div>" + dashboard(44, 246, 812)
)  # fmt: skip
SHARED = (
    words("left:64px;top:44px;width:760px", 66, 25, FREE, over="Deprecify, version 2")
    + sun(950, 342, 330) + "</div>" + dashboard(64, 342, 1072)
)  # fmt: skip
DIAGRAM = (
    '<div class="column" style="left:28px;width:230px"><h2>What it reads</h2>'
    + box("Your code", "Python, JavaScript, TypeScript and Java, and your settings files")
    + box("Your packages", "16 kinds of package and lock files")
    + box("Public data", "153 dated API shutdowns and changes, a daily security list, and the "
          "package registries")
    + '</div><div class="arrow" style="left:266px"></div>'
    '<div class="column home" style="left:332px;width:292px"><h2>On your computer</h2>'
    + box("Read", "Your code is never run or sent", 1)
    + box("Check", "Six kinds of problem", 2)
    + box("Fix", "On a copy, every line shown", 3)
    + box("Test", "Your tests, in Docker, offline", 4)
    + box("Save", "Only to a new branch", 5)
    + '</div><div class="arrow" style="left:612px"></div>'
    '<div class="column" style="left:664px;width:208px"><h2>Where you see it</h2>'
    + box("Dashboard", "<span>In your browser, answering only to you</span>")
    + box("Terminal", "Text, JSON, HTML, Markdown or SARIF")
    + box("GitHub Action", "What is new in a pull request")
    + box("AI assistants", "They ask before they write")
    + "</div>"
)  # fmt: skip

IMAGES = {
    # file: (width, height, pixel ratio, class, body)
    "docs/images/readme-hero.jpg": (900, 470, 2, "sky", HERO),
    "docs/images/how-it-works.png": (900, 468, 2, "plain", DIAGRAM),
    "website/public/og.jpg": (1200, 630, 1, "sky", SHARED),
}


def draw(out: Path, width: int, height: int, ratio: int, kind: str, body: str) -> None:
    css = f":root {{ --w: {width}px; --h: {height}px; }}{STYLE}"
    with tempfile.TemporaryDirectory() as tmp:
        page = Path(tmp) / "page.html"
        page.write_text(
            f'<!doctype html><meta charset="utf-8"><link rel="stylesheet" href="{THEME}">'
            f'<style>{css}</style><body class="{kind}">{body}',
            encoding="utf-8",
        )
        subprocess.run(
            [CHROME, "--headless=new", "--disable-gpu", "--hide-scrollbars",
             f"--force-device-scale-factor={ratio}", "--allow-file-access-from-files",
             "--virtual-time-budget=3000", f"--window-size={width},{height}",
             f"--screenshot={out}", page.as_uri()],
            check=True, capture_output=True,
        )  # fmt: skip


def main() -> None:
    only = set(sys.argv[1:])
    for file, picture in IMAGES.items():
        if not only or Path(file).name in only:
            draw(ROOT / file, *picture)
            print(file)


if __name__ == "__main__":
    main()
