"""Which Python, Node.js and Java a project runs on, and when each stops getting security
updates.

* `data.toml`: the dates, from each project's own page
* `find`:      the files that name a version: .python-version, Dockerfile, pom.xml
* `read`:      how each of those writes it, and `workflows` for GitHub's
* `versions`:  what still gets updates, and what to move to
"""

from deprecify.runtimes.find import Runs, find
from deprecify.runtimes.versions import Runtime, runtimes

__all__ = ["Runs", "Runtime", "find", "runtimes"]
