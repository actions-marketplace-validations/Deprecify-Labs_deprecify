"""Start the dashboard: bind a port, start the scan and the server, open the browser."""

from __future__ import annotations

import errno
import secrets
import socket
import threading
import time
import webbrowser
from pathlib import Path

import uvicorn

from deprecify.ui.fixes import Fixes
from deprecify.ui.saved import opened
from deprecify.ui.server import create_app

LOOPBACK = {"127.0.0.1", "localhost", "::1"}
WILDCARD = {"0.0.0.0", "::"}
TRIES = 20  # ports tried after the one asked for, when it is taken


def bind(host: str, port: int) -> socket.socket:
    """A listening socket on `port`, or the next free one. Port 0 lets the system choose."""
    family = socket.AF_INET6 if ":" in host else socket.AF_INET
    last: OSError | None = None
    for candidate in [port + n for n in range(TRIES if port else 1)]:
        sock = socket.socket(family, socket.SOCK_STREAM)
        try:
            sock.bind((host, candidate))
        except OSError as exc:
            sock.close()
            if exc.errno != errno.EADDRINUSE:
                raise
            last = exc
            continue
        sock.listen(128)
        return sock
    raise OSError(f"ports {port} to {port + TRIES - 1} are all in use") from last


def allowed_hosts(host: str, port: int) -> set[str] | None:
    """The Host headers a browser sends to this server; None (any) off the loopback."""
    if host not in LOOPBACK:
        return None
    return {f"{name}:{port}" for name in ("127.0.0.1", "localhost", "[::1]")}


def _open_when_started(server: uvicorn.Server, url: str) -> None:
    deadline = time.monotonic() + 15
    while not server.started and time.monotonic() < deadline:
        time.sleep(0.05)
    if server.started:
        webbrowser.open(url)


def run(
    root: Path,
    *,
    host: str,
    port: int,
    exclude: list[str],
    password: str | None,
    open_browser: bool,
    say=print,
) -> None:
    """Serve the dashboard until Ctrl+C. Without a password, the token is new each time."""
    state = opened(root, exclude)  # before the port, so a bad file is said at once
    sock = bind(host, port)
    port = sock.getsockname()[1]
    made = "" if password else secrets.token_urlsafe(24)  # printed; a password never is
    fixes = Fixes(state)
    app = create_app(state, password or made, allowed_hosts(host, port), fixes)
    name = f"[{host}]" if ":" in host else host
    url = f"http://{name}:{port}/"
    if host in WILDCARD:  # 0.0.0.0 isn't an address a browser can open
        say(f"Deprecify dashboard: port {port}, every network address (sign in with the password)")
    elif password:
        say(f"Deprecify dashboard: {url} (sign in with the password)")
    else:
        url += f"#token={made}"
        say(f"Deprecify dashboard: {url}")
    doing = "Scanning in the background." if state.rescan() else f"Showing {root}, saved earlier."
    say(f"{doing} Press Ctrl+C to stop.")
    server = uvicorn.Server(uvicorn.Config(app, log_level="warning", access_log=False))
    if open_browser and host not in WILDCARD:
        threading.Thread(target=_open_when_started, args=(server, url), daemon=True).start()
    try:
        server.run(sockets=[sock])
    finally:
        fixes.discard({})  # its copies in the temporary folder
