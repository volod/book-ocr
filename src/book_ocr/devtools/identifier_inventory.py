"""Hold every identifier-producing or identifier-bearing site to one declared inventory.

kn-ontology's scanner finds the sites: hash calls, key derivations, identifier helpers, contract
fields, and rendered names. The inventory gives each one a role and a disposition: `registered` for
a content key of the shared scheme, `keep` for a digest, anchor, locator, or logical name whose form
stays. An undeclared site is refused, and so is a content key made by any call but the key
functions of `contracts/keys.py`.
"""

from collections import Counter
from pathlib import Path
from typing import Final

from kn_ontology.devtools.identifier_inventory import scan

CONTENT_KEY: Final = "content key"
REGISTERED: Final = "registered"
KEEP: Final = "keep"
HEADER: Final = "site\tcount\trole\tdisposition"
_KEY_MODULE: Final = "contracts/keys"
_HASHES: Final = frozenset(("sha256", "blake2b", "md5", "hexdigest", "digest", "uuid4", "uuid5"))
# What a hash outside the key module may be. None of these names a keyed record.
HASH_ROLES: Final = frozenset(
    ("integrity digest", "cache key", "block anchor", "text anchor", "sampling seed", "run id")
)


def inventory_problems(package: Path, inventory: Path) -> list[str]:
    """Undeclared, stale, or misdeclared sites of ``package``."""
    header, *rows = inventory.read_text(encoding="ascii").splitlines()
    problems = [] if header == HEADER else [f"{inventory}: unexpected header"]
    declared: Counter[str] = Counter()
    for row in rows:
        site, count, role, disposition = row.split("\t")
        if site in declared:
            problems.append(f"{site}: declared twice")
        declared[site] = int(count)
        problems += [f"{site}: {problem}" for problem in _row_problems(site, role, disposition)]
    if list(declared) != sorted(declared):
        problems.append(f"{inventory}: sites are not in order")
    actual = scan(package)
    return problems + [
        f"{site}: declared {declared[site]}, found {actual[site]}"
        for site in sorted(actual.keys() | declared.keys())
        if actual[site] != declared[site]
    ]


def _row_problems(site: str, role: str, disposition: str) -> list[str]:
    if (role == CONTENT_KEY) != (disposition == REGISTERED) or disposition not in (
        REGISTERED,
        KEEP,
    ):
        return [f"a {role!r} cannot be {disposition!r}"]
    if site.startswith(_KEY_MODULE) or site.rsplit(" ", 1)[1] not in _HASHES:
        return []
    return [] if role in HASH_ROLES else [f"hashes a {role} outside the key module"]
