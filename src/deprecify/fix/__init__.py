"""Fix it: make a change on a clean copy, test it, and save it to a branch of its own.

* `snapshot`: the copy, of the last commit
* `make`:     the change: Deprecify's recipes, a model that a person picked, another version
              of a package (`upgrade/`), or a package taken out
* `locking`:  lockfiles, written by their own tool in a container
* `after`:    the audit again, on the changed copy
* `testing`:  the project's tests, before and after
* `save`:     a new branch or a patch. The files in the folder are never touched
* `job`:      all of it, in the background
"""

from deprecify.fix.git import GitError
from deprecify.fix.job import Job

__all__ = ["GitError", "Job"]
