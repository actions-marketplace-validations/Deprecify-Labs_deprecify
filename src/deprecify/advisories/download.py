"""Get the security list, once a day.

`latest.json` says which file is the newest and its SHA-256. The file is only used when it
matches, so a broken or half-finished download never replaces a good one, and without the
internet the one from before still works. Both requests are the same for everybody: an address,
and nothing about you, this computer or your code.

DEPRECIFY_ADVISORIES names another place with the same two files: an https address or a folder.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import urllib.request
from datetime import UTC, datetime, timedelta
from pathlib import Path

from deprecify.advisories.data import FORMAT
from deprecify.advisories.kept import SecurityList, opened
from deprecify.places import data_folder, write_whole

HOME = "https://github.com/Deprecify-Labs/deprecify/releases/download/advisories"
DAILY = timedelta(hours=20)  # so a scan every morning gets a new one every morning
TIMEOUT = 20  # seconds
MOST = 60_000_000  # bytes
_NAME = re.compile(r"advisories-[\w-]+\.zip")


def folder() -> Path:
    return data_folder() / "advisories"


def fetch(address: str) -> bytes:
    """A file from the web or from a folder. Never anything but https on the web."""
    if not address.startswith("https://"):
        return Path(address).read_bytes()
    request = urllib.request.Request(address, headers={"User-Agent": "deprecify"})
    with urllib.request.urlopen(request, timeout=TIMEOUT) as response:
        if not response.url.startswith("https://"):
            raise ValueError("the address led to one that isn't https")
        body = response.read(MOST + 1)
    if len(body) > MOST:
        raise ValueError("the security list is too big")
    return body


def _about(raw: bytes) -> dict:
    about = json.loads(raw)
    if about["format"] > FORMAT:
        raise ValueError("it was made for a newer Deprecify: update Deprecify")
    if not _NAME.fullmatch(about["file"]) or not re.fullmatch(r"[0-9a-f]{64}", about["sha256"]):
        raise ValueError("it isn't a security list")
    return {"made": about["made"], "counts": about["counts"], **about}


def _good(body: bytes, about: dict) -> bool:
    return hashlib.sha256(body).hexdigest() == about["sha256"]


def kept() -> dict | None:
    """What the list on this computer says about itself, if it's there and whole."""
    try:
        about = _about((folder() / "latest.json").read_bytes())
        return about if _good((folder() / about["file"]).read_bytes(), about) else None
    except (OSError, ValueError, KeyError, TypeError):
        return None


def _update(have: dict | None, now: datetime) -> dict:
    home = (os.environ.get("DEPRECIFY_ADVISORIES") or HOME).rstrip("/")
    about = _about(fetch(f"{home}/latest.json"))
    if have is None or have["sha256"] != about["sha256"]:
        body = fetch(f"{home}/{about['file']}")
        if not _good(body, about):
            raise ValueError("its checksum is wrong, so it wasn't used")
        write_whole(folder() / about["file"], body)
    about["looked"] = now.isoformat(timespec="seconds")
    write_whole(folder() / "latest.json", json.dumps(about).encode())
    for old in folder().glob("advisories-*.zip"):
        if old.name != about["file"]:
            old.unlink(missing_ok=True)
    return about


def get(*, offline: bool = False, now: datetime | None = None) -> SecurityList:
    """The list, downloaded first when the last look was before today. Never raises for a
    failed download: `note` says what happened, and the list from before is used."""
    now, about, note = now or datetime.now(UTC), kept(), ""
    fresh = about is not None and now - datetime.fromisoformat(about["looked"]) < DAILY
    if not offline and not fresh:
        try:
            about = _update(about, now)
        except (OSError, ValueError, KeyError, TypeError) as exc:  # URLError is an OSError
            note = f"Today's security list couldn't be downloaded: {getattr(exc, 'reason', exc)}."
    if about is None:
        return SecurityList(note=note or "There is no security list on this computer yet.")
    return opened(folder(), about, note)
