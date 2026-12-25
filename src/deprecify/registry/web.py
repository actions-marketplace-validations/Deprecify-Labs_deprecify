"""One small file from a registry. Each thread keeps its connection open, so a thousand small
requests take seconds and not minutes."""

from __future__ import annotations

import gzip
import http.client
import io
import ssl
import threading
import urllib.request
from urllib.error import HTTPError
from urllib.parse import urlsplit

HOSTS = ("pypi.org", "files.pythonhosted.org", "registry.npmjs.org", "repo1.maven.org")
HEADERS = {"User-Agent": "deprecify", "Accept-Encoding": "gzip"}
TIMEOUT = 15  # seconds
MOST = 30_000_000  # bytes, unpacked
_GONE = (404, 405, 410, 451)  # there is no such package, or no longer
_mine = threading.local()


def _unpacked(body: bytes, how: str | None) -> bytes:
    if how == "gzip":
        with gzip.GzipFile(fileobj=io.BytesIO(body)) as file:
            body = file.read(MOST + 1)
    if len(body) > MOST:
        raise ValueError("the answer is too big")
    return body


def _through_proxy(host: str, path: str, headers: dict) -> bytes | None:
    request = urllib.request.Request(f"https://{host}{path}", headers=headers)
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT) as answer:
            return _unpacked(answer.read(MOST + 1), answer.headers.get("Content-Encoding"))
    except HTTPError as exc:
        if exc.code in _GONE:
            return None
        raise


def _ask(host: str, path: str, headers: dict) -> tuple[int, http.client.HTTPResponse, bytes]:
    open_now = _mine.__dict__.setdefault("open", {})
    for again in (True, False):
        line = open_now.get(host)
        if line is None:
            line = open_now[host] = http.client.HTTPSConnection(
                host, timeout=TIMEOUT, context=ssl.create_default_context()
            )
        try:
            line.request("GET", path, headers=headers)
            answer = line.getresponse()
            return answer.status, answer, answer.read(MOST + 1)
        except (http.client.HTTPException, OSError) as exc:
            line.close()
            open_now.pop(host, None)
            if not again or isinstance(exc, TimeoutError):  # it had been closed: once more
                raise OSError(str(exc) or exc.__class__.__name__) from exc
    raise OSError("unreachable")


def get(host: str, path: str, span: str = "") -> bytes | None:
    """The body, or None when the registry has no such page. Raises OSError for the rest.
    `span`: only these bytes, such as "0-1023", or "-1024" for the last ones."""
    if host not in HOSTS:
        raise ValueError(host)
    headers = (
        {**HEADERS, "Range": f"bytes={span}", "Accept-Encoding": "identity"} if span else HEADERS
    )
    if urllib.request.getproxies().get("https"):
        return _through_proxy(host, path, headers)
    for _ in range(3):
        status, answer, body = _ask(host, path, headers)
        if status in (301, 302, 307, 308):
            to = urlsplit(answer.headers.get("Location", ""))
            if to.netloc not in ("", host):
                return None
            path = to.path
            continue
        if status in _GONE:
            return None
        if status != (206 if span else 200):
            raise OSError(f"{host} answered {status}")
        return _unpacked(body, answer.headers.get("Content-Encoding"))
    return None
