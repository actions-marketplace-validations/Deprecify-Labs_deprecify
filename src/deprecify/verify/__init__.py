"""`deprecify migrate --verify`: run the project's own tests before and after a migration.

* `project`: which Python to use, what to install, whether there are pytest tests
* `sandbox`: a Docker container (no network for the tests, no host environment)
* `local`:   this machine, when asked
* `runner`:  copy the project without secrets, install it, run pytest under coverage
* `results`: read pytest's JUnit XML and coverage.py's JSON
* `model`:   the labels: verified (tests pass and ran the change), needs review, breaks tests
* `engine`:  `verify()`: before, after, and which recipe broke what
"""

from deprecify.verify.engine import verify
from deprecify.verify.local import Local
from deprecify.verify.model import BROKEN, REVIEW, VERIFIED, Label, Verification
from deprecify.verify.sandbox import Docker

__all__ = ["BROKEN", "REVIEW", "VERIFIED", "Docker", "Label", "Local", "Verification", "verify"]
