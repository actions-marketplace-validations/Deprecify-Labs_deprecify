"""What the page can change: the project's choices (deprecify.toml) and this computer's
settings. A saved report can change nothing."""

from __future__ import annotations

import errno
from dataclasses import asdict

from starlette.concurrency import run_in_threadpool
from starlette.requests import Request
from starlette.responses import JSONResponse, Response
from starlette.routing import Route

from deprecify import settings
from deprecify.ui import choosing
from deprecify.ui.state import State

READ_ONLY = (
    "This copy of the project is read-only. Change deprecify.toml in the project itself, then scan "
    "again."
)


def _settings(state: State, body: dict) -> None:
    settings.save(settings.changed(settings.load(), body))


def _route(path: str, state: State, change) -> Route:
    async def run(request: Request) -> Response:
        if not state.live and change is not _settings:
            return JSONResponse({"error": "this is a saved report"}, status_code=409)
        try:
            body = await request.json()
            if not isinstance(body, dict):
                raise ValueError("expected a JSON object")
            await run_in_threadpool(change, state, body)
        except (ValueError, TypeError) as exc:
            return JSONResponse({"error": str(exc)}, status_code=400)
        except OSError as exc:  # a read-only folder, or a full disk
            shut = exc.errno in (errno.EROFS, errno.EACCES) and change is not _settings
            said = READ_ONLY if shut else f"couldn't save: {exc.strerror}"
            return JSONResponse({"error": said}, status_code=409)
        if change is not _settings:
            await run_in_threadpool(state.settle)
        return JSONResponse({"ok": True})

    return Route(path, run, methods=["POST"])


def routes(state: State) -> list[Route]:
    changes = {
        "ignore": choosing.ignore,
        "unignore": choosing.unignore,
        "skip": choosing.skip,
        "licences": choosing.licences,
        "settings": _settings,
    }
    current = Route("/api/settings", lambda request: JSONResponse(asdict(settings.load())))
    return [current, *(_route(f"/api/{name}", state, change) for name, change in changes.items())]
