"""gradle.lockfile: `group:artifact:version=configurations`. It doesn't say what brings in what."""

from __future__ import annotations

from deprecify.known_apis import MAVEN
from deprecify.packages.model import Lock, Package


def read(text: str, file: str) -> Lock:
    lock = Lock()
    for line in text.splitlines():
        name, _, used_in = line.strip().partition("=")
        parts = name.split(":")
        if len(parts) != 3 or name.startswith("#"):
            continue
        tests = all(part.lower().startswith("test") for part in used_in.split(",") if part)
        lock.packages.append(
            Package(MAVEN, f"{parts[0]}:{parts[1]}", parts[2], file, name, dev=tests)
        )
    return lock
