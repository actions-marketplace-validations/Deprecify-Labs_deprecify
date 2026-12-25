"""The page's own files: HTML, CSS, JavaScript, the theme and its fonts. The list is made
when the server starts, so a request can only name a file on it."""

from __future__ import annotations

from importlib import resources

from starlette.responses import PlainTextResponse, Response

from deprecify import theme

TYPES = {
    ".html": "text/html; charset=utf-8",
    ".js": "text/javascript; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".svg": "image/svg+xml",
    ".woff2": "font/woff2",
}


def _static() -> dict[str, bytes]:
    folder = resources.files("deprecify.ui") / "static"
    found = {item.name: item.read_bytes() for item in folder.iterdir() if item.is_file()}
    found |= {f"pages/{item.name}": item.read_bytes()
              for item in (folder / "pages").iterdir() if item.is_file()}  # fmt: skip
    found["theme.css"] = theme.css().encode()
    return found | {f"fonts/{name}": theme.font(name) for name in theme.FONTS}


def _type(name: str) -> str | None:
    return TYPES.get(name[name.rfind(".") :])


ASSETS = {name: body for name, body in sorted(_static().items()) if _type(name)}


def asset(name: str) -> Response:
    if name not in ASSETS:
        return PlainTextResponse("Not found", 404)
    return Response(ASSETS[name], media_type=_type(name))
