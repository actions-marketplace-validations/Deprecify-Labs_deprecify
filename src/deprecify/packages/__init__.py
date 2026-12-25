"""Every package a repository uses: which version, which file says so, and what brings it in.

* `model`:       a `Package`, and the `Inventory` of them all
* `inventory`:   `read()`: every lockfile, and the manifests that no lockfile covers
* `python_locks`, `npm_lock`, `yarn_lock`, `pnpm_lock`, `java_lock`: one reader for each format
* `imports`:     which files import what, collected while the scanner reads the code
* `modules`:     the name a package is imported by, when it isn't its own
* `used`:        the places in the code that import a package
* `lines`:       the line of a file that names a package

Files are only read, never run.
"""

from deprecify.packages.inventory import read
from deprecify.packages.model import Inventory, Package

__all__ = ["Inventory", "Package", "read"]
