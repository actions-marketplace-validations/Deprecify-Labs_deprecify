"""One fix, from the click to the saved branch. It runs in the background, and the page asks
how far it is. Everything happens on copies in a temporary folder."""

from __future__ import annotations

import shutil
import tempfile
import threading
from pathlib import Path

from deprecify.audit.problem import Problem
from deprecify.fix import after, judge, locking, save, words
from deprecify.fix.make import Made, make
from deprecify.fix.snapshot import Snapshot, take
from deprecify.fix.tested import SKIPPED, Tested

WORKING, READY, NOTHING, FAILED = "working", "ready", "nothing", "failed"


class Job:
    def __init__(self, root: Path, problems: list[Problem], picked: dict[str, str],
                 skip: tuple[str, ...], sandbox) -> None:  # fmt: skip
        """`sandbox()` gives a place to run tools and tests, or None when there is none."""
        self.root, self.problems, self.picked, self.skip = root, problems, picked, skip
        self._sandbox, self._box = sandbox, None
        self.state, self.step, self.error = WORKING, "Starting", ""
        self.at: Snapshot | None = None
        self.made: Made | None = None
        self.tested, self.left = Tested(), {}
        self.saved: dict[str, str] | None = None
        self.stopped = threading.Event()
        self._work = Path(tempfile.mkdtemp(prefix="deprecify-fix-")).resolve()

    def say(self, step: str) -> None:
        self.step = step

    def run(self) -> None:
        try:
            self._run()
        except Exception as exc:  # shown on the page; the dashboard keeps running
            self.state, self.error = FAILED, f"{exc.__class__.__name__}: {exc}"

    def _run(self) -> None:
        self.say("Making a clean copy of your last commit")
        self.at = take(self.root, self._work / "copy")
        self.say("Working out the change")
        made = make(self.at.tree, self.problems, self.picked, self.skip)
        self.made = made  # the page can show it from here on
        if not (made.report.changes or made.locks or made.hand):
            self.state, self.error = NOTHING, judge.why_nothing(self.problems, self.at.unsaved)
            return
        self._box = None if self.stopped.is_set() else self._sandbox()
        locking.update(made, self._box, self._work, self.say)
        self.say("Checking the change")
        self.left = after.left(self.at.tree, made, self.problems, self.skip, self._work,
                               self.say)  # fmt: skip
        self.tested = self._test(made)
        self.state, self.step = READY, ""

    def _test(self, made: Made) -> Tested:
        if not self.stopped.is_set():
            found = judge.test(self.at.tree, made, self.problems, self.left, self._box,
                               self._work, self.say)  # fmt: skip
        return Tested(why=SKIPPED) if self.stopped.is_set() else found

    def solved(self) -> list[Problem]:
        """What the change is about: the problems it solves, also the ones it solves in some
        places only. All of them if it solves none."""
        done = [p for p in self.problems
                if len(self.left.get(p.id, {}).get("places", ())) < len(p.places)]  # fmt: skip
        return done or self.problems

    def skip_tests(self) -> None:
        """Stop what runs in a container. The change itself stays."""
        self.stopped.set()
        if self._box is not None:
            self._box.stop()

    def discard(self) -> None:
        self.skip_tests()
        shutil.rmtree(self._work, ignore_errors=True)

    def save(self) -> dict[str, str]:
        """Save it as a new branch, once. Raises GitError when Git refuses."""
        if self.saved is None:
            name = save.branch_name(self.at.top, words.title(self.solved(), self.picked))
            text = words.message(self.solved(), self.picked, self.tested)
            save.to_branch(self.at, self.made.report.changes, text, name)
            self.saved = {"branch": name}
        return self.saved

    def patch(self) -> str:
        return save.patch(self.made.report.changes)
