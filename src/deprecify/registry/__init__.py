"""What PyPI, npm and Maven Central say about a package: its newest version, its licence and
what it needs.

* `web`:                  one small request, over a connection that stays open
* `pypi`, `npm`, `maven`: what to ask each one, and how to read the answer
* `kept`:                 answers from before, on this computer
* `installed`:            the same facts from packages installed in the project's own folder
* `asker`:                runs the requests, and gives up in time
* `lookup`:               all of it together, for a whole inventory

Only the names of public packages are sent, to the registry that a package manager would ask
too. Settings can turn it off, and `--offline` skips it.
"""

from deprecify.registry.lookup import look_up
from deprecify.registry.model import About, Facts

__all__ = ["About", "Facts", "look_up"]
