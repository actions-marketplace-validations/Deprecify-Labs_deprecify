"""Java projects: Maven or Gradle, with JaCoCo's agent for line coverage.

The install step, with the network, downloads everything (Maven resolves its test runner
by running surefire on a filter no test matches, so no project code runs). The tests then
run offline. JaCoCo is attached through JAVA_TOOL_OPTIONS, so a project's own argLine stays.
"""

from __future__ import annotations

import re
import shutil
import urllib.request
from pathlib import Path

from deprecify.verify.java_scripts import AGENT, BUILDS, FETCH, PLACEHOLDER, REPORT
from deprecify.verify.reports import jacoco, junit
from deprecify.verify.runner import OUT, Run

JACOCO = "0.8.16"  # the latest on Maven Central on 15 Dec 2026
JARS = {"agent.jar": "org.jacoco.agent/{v}/org.jacoco.agent-{v}-runtime.jar",
        "cli.jar": "org.jacoco.cli/{v}/org.jacoco.cli-{v}-nodeps.jar"}  # fmt: skip
CENTRAL = "https://repo1.maven.org/maven2/org/jacoco/"


class JavaTools:
    kind, files = "java", (".java",)
    manifests = ("pom.xml", ".gradle", ".gradle.kts", ".versions.toml", ".lockfile")

    def __init__(self, build: str, image: str, cache: Path) -> None:
        self.build, self.image, self.cache = build, image, cache
        self.runner = "Maven" if build == "maven" else "Gradle"
        gradle = "./gradlew" if image.startswith("eclipse") else "gradle"
        self.steps = [s.format(g=gradle) for s in BUILDS[build]]

    def setup(self) -> str:
        return self.steps[0]

    def prepare(self, tree: Path) -> None:
        """JaCoCo's jars (from Maven Central, once), and for Maven a class with no tests in
        each test folder, so setup resolves surefire's runner without running project code."""
        for folder in tree.rglob("src/test/java") if self.build == "maven" else ():
            (folder / "DeprecifyPlaceholder.java").write_text(PLACEHOLDER, encoding="utf-8")
        (tree / OUT / "fetch.gradle").write_text(FETCH, encoding="utf-8")
        (tree / OUT / "jacoco").mkdir(parents=True, exist_ok=True)
        for name, path in JARS.items():
            kept = self.cache / "jacoco" / JACOCO / name
            if not kept.is_file():
                kept.parent.mkdir(parents=True, exist_ok=True)
                url = CENTRAL + path.format(v=JACOCO)
                with urllib.request.urlopen(url, timeout=60) as response:
                    kept.write_bytes(response.read())
            shutil.copy(kept, tree / OUT / "jacoco" / name)

    def test(self) -> str:
        report = REPORT.format(classes=self.steps[2], out=OUT)
        return f"({AGENT} && {self.steps[1]}); code=$?; {report}; exit $code"

    def read(self, tree: Path) -> Run | None:
        found = junit(tree.glob(self.steps[3]))
        if found is None:
            return None
        sources = [
            p.relative_to(tree).as_posix() for p in tree.rglob("src/main/java") if p.is_dir()
        ]
        ran, code = jacoco(tree / OUT / "jacoco.xml", tree, sources)
        return Run(found, ran, measured=code)


def _gradle_java(root: Path) -> int:
    """A JDK the project's Gradle runs on: 21 from Gradle 8.5, 17 from 7.3, else 11."""
    props = root / "gradle" / "wrapper" / "gradle-wrapper.properties"
    found = (
        re.search(r"gradle-(\d+)\.(\d+)", props.read_text(encoding="utf-8"))
        if props.is_file()
        else None
    )
    version = (int(found[1]), int(found[2])) if found else (8, 14)
    return 21 if version >= (8, 5) else 17 if version >= (7, 3) else 11


def plan(root: Path, cache: Path) -> JavaTools | None:
    if not any(root.rglob("src/test/java/**/*.java")):
        return None
    if (root / "pom.xml").is_file():
        return JavaTools("maven", "maven:3.9-eclipse-temurin-21", cache)
    if (root / "build.gradle").is_file() or (root / "build.gradle.kts").is_file():
        wrapper = (root / "gradlew").is_file()
        image = f"eclipse-temurin:{_gradle_java(root)}-jdk" if wrapper else "gradle:8.14-jdk21"
        return JavaTools("gradle", image, cache)
    return None
