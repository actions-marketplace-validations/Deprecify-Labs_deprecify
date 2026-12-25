"""The notices file of an audited project: what it ships, without the tools of its developers."""

from __future__ import annotations

from deprecify.audit.licences import licence
from deprecify.audit.result import Audit
from deprecify.licences import UNKNOWN
from deprecify.licences.notices import notices
from deprecify.registry.installed import Installed


def notices_file(audit: Audit) -> str:
    stock, seen = audit.stock, {}
    local = Installed(stock.root)
    for package in stock.inventory.packages:
        if not package.dev and package.key not in stock.inventory.own:
            seen.setdefault((*package.key, package.version), package)
    shipped = [seen[at] for at in sorted(seen, key=lambda at: (at[1], at[0], at[2]))]
    return notices(audit.repo["name"], (
        (package, licence(stock, package) or UNKNOWN, local.folder(package)) for package in shipped
    ))  # fmt: skip
