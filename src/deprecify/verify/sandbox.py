"""Where a project's install and tests run: a container (verify/local.py: this machine).

The container gets a copy of the project and nothing else: no host environment variables,
a read-only system, no added privileges, a non-root user, and for the tests, no network.
Installing dependencies needs the network, so that step runs separately, before.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import uuid
from dataclasses import dataclass
from pathlib import Path


def caches(root: str) -> list[tuple[str, str]]:
    """Where each tool keeps downloads, under one cache folder: uv, npm, corepack, Maven, Gradle."""
    return [("UV_CACHE_DIR", root), ("npm_config_cache", f"{root}/npm"),
            ("COREPACK_HOME", f"{root}/corepack"), ("GRADLE_USER_HOME", f"{root}/gradle"),
            ("MAVEN_OPTS", f"-Dmaven.repo.local={root}/m2")]  # fmt: skip


@dataclass
class Result:
    code: int
    output: str


TEXT = {"text": True, "encoding": "utf-8", "errors": "replace"}  # the same on every OS


def _as_me() -> tuple[str, ...]:
    """Run as this user, so files the tests write stay ours. Windows has no user ids;
    Docker Desktop there maps file ownership itself."""
    return ("--user", f"{os.getuid()}:{os.getgid()}") if hasattr(os, "getuid") else ()


class Docker:
    name = "a Docker container: no network for the tests, no host environment"

    def __init__(self, cache: Path) -> None:
        self.cache, self._running, self._stopped = cache, "", False

    def stop(self) -> None:
        """End what is running now, and start nothing more. Called from another thread."""
        self._stopped = True
        subprocess.run(["docker", "kill", self._running], capture_output=True, timeout=60)

    @staticmethod
    def available() -> bool:
        if shutil.which("docker") is None:
            return False
        probe = subprocess.run(["docker", "info"], capture_output=True, timeout=30)
        return probe.returncode == 0

    def run(self, work: Path, script: str, *, network: bool, timeout: int, image: str) -> Result:
        if self._stopped:
            return Result(130, "stopped")
        self.cache.mkdir(parents=True, exist_ok=True)
        self._running = name = f"deprecify-verify-{uuid.uuid4().hex[:12]}"
        env = [part for key, value in caches("/cache") for part in ("-e", f"{key}={value}")]
        command = [
            "docker", "run", "--rm", "--name", name, "--read-only", "--tmpfs", "/tmp:rw,exec",
            "-e", "MAVEN_CONFIG=/tmp/.m2",  # the Maven image copies its settings there
            "--cap-drop", "ALL", "--security-opt", "no-new-privileges", "--pids-limit", "512",
            *_as_me(), "-e", "HOME=/tmp",
            "-e", "UV_PYTHON_DOWNLOADS=never", *env,
            "-v", f"{work}:/work", "-v", f"{self.cache}:/cache", "-w", "/work",
            *(() if network else ("--network", "none")),
            image, "sh", "-c", script,
        ]  # fmt: skip
        try:
            done = subprocess.run(command, capture_output=True, timeout=timeout, **TEXT)
        except subprocess.TimeoutExpired:
            subprocess.run(["docker", "kill", name], capture_output=True, timeout=60)
            return Result(124, f"timed out after {timeout} s")
        return Result(done.returncode, done.stdout + done.stderr)
