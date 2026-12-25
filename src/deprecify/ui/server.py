"""The dashboard's web app. Every /api/ call needs the access token; the page needs none.

The token travels in an `Authorization` header, never in a cookie, so another site open
in the same browser can't make requests that carry it. Requests for any other host name
are refused, which stops DNS rebinding.
"""

from __future__ import annotations

import secrets

from starlette.applications import Starlette
from starlette.middleware import Middleware
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse, PlainTextResponse, Response
from starlette.routing import Route

from deprecify.ui import actions, built_on
from deprecify.ui.ai_key import ai_key
from deprecify.ui.assets import asset
from deprecify.ui.fixes import Fixes
from deprecify.ui.fixes import routes as fix_routes
from deprecify.ui.state import State

HEADERS = {
    "Content-Security-Policy": "default-src 'self'; img-src 'self' data:; object-src 'none'; "
    "base-uri 'none'; form-action 'none'; frame-ancestors 'none'",
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "no-referrer",
    "Cross-Origin-Opener-Policy": "same-origin",
    "Cross-Origin-Resource-Policy": "same-origin",
    "Cache-Control": "no-store",
}


def create_app(
    state: State, token: str, hosts: set[str] | None, fixes: Fixes | None = None
) -> Starlette:
    """`hosts`: the Host headers to accept, such as "127.0.0.1:8787"; None accepts any."""

    async def guard(request: Request, call_next) -> Response:
        if hosts is not None and request.headers.get("host", "") not in hosts:
            return PlainTextResponse("Unknown host", status_code=400, headers=HEADERS)
        if request.url.path.startswith("/api/"):
            given = request.headers.get("authorization", "").removeprefix("Bearer ")
            if not secrets.compare_digest(given.encode(), token.encode()):
                return JSONResponse({"error": "token"}, status_code=401, headers=HEADERS)
        response = await call_next(request)
        response.headers.update(HEADERS)
        return response

    async def report(request: Request) -> Response:
        if state.data is None:
            return JSONResponse(state.status(), status_code=503 if state.error else 202)
        return JSONResponse({"status": state.status(), **state.data})

    async def rescan(request: Request) -> Response:
        started = state.rescan()
        return JSONResponse(state.status(), status_code=202 if started else 409)

    def code(request: Request) -> Response:
        file, line = request.query_params.get("file", ""), request.query_params.get("line", "")
        found = state.snippet(file, int(line)) if line.isdigit() else None
        return JSONResponse(found) if found else JSONResponse({"error": "not found"}, 404)

    routes = [
        Route("/", lambda request: asset("index.html")),
        Route("/assets/{name:path}", lambda request: asset(request.path_params["name"])),
        Route("/api/status", lambda request: JSONResponse(state.status())),
        Route("/api/report", report),
        Route("/api/rescan", rescan, methods=["POST"]),
        Route("/api/code", code),
        Route("/api/ai-key", ai_key, methods=["GET", "POST", "DELETE"]),
        *actions.routes(state),
        *built_on.routes(state),
        *fix_routes(fixes or Fixes(state), state),
    ]
    middleware = [Middleware(BaseHTTPMiddleware, dispatch=guard)]
    return Starlette(routes=routes, middleware=middleware)
