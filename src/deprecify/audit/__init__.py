"""`audit()`: a health check of a repository, and one list of everything wrong with it.

* `problem`:   the one shape every kind of problem has
* `score`:     the health score out of 100
* `parts`:     own code, tests, examples or docs
* `shutdowns`: deprecations as problems
* `security`:  known weaknesses and harmful packages
* `outdated`:  packages far behind, and Python, Node.js and Java versions without support
* `licences`:  licences that ask for something
* `unused`:    packages that nothing uses
* `stock`:     everything the project is built on, and what is known about it
* `services`:  what the code talks to, and every date in order
* `packages`:  one row for each package, for the chart and the lists
* `choices`:   deprecify.toml, with what a team skips and ignores; `choices_edit` writes it
* `saved`:     one entry a day on this computer, for History
* `repo`:      name, branch and commit, read from .git without running git
* `engine`:    `audit()` itself, and `result`: what it gives
* `report`:    the JSON that the dashboard reads
"""

from deprecify.audit.engine import audit
from deprecify.audit.problem import KINDS, SEVERITIES, Place, Problem
from deprecify.audit.report import to_dict
from deprecify.audit.result import Audit

__all__ = ["KINDS", "SEVERITIES", "Audit", "Place", "Problem", "audit", "to_dict"]
