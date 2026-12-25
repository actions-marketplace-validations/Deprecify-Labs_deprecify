"""Move a package to another version: in the manifests, then in the lockfiles.

* `step`:    what to move, from where to where, and what the project says about it
* `ranges`:  what a manifest should ask for, close to what it asks for now
* `python`, `node`, `java`: the edit in each kind of manifest
* `locks`:   the package manager's own command for each lockfile, run in a sandbox
"""

from deprecify.fix.upgrade.manifest import edit
from deprecify.fix.upgrade.step import Step, steps

__all__ = ["Step", "edit", "steps"]
