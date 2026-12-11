"""Earlier versions of a published export that its current model still reads.

An additive minor release keeps its predecessor readable, so a knowledge package written before
it still verifies. Each earlier version keeps its published schema file under `schemas/`, pinned
here by the SHA-256 a package written then lists.
"""

import hashlib
from pathlib import Path

from book_ocr.contracts.package import PACKAGE_PREVIOUS_VERSION, PACKAGE_SCHEMA_ID
from book_ocr.contracts.scan_condition import (
    SCAN_CONDITION_PREVIOUS_VERSION,
    SCAN_CONDITION_SCHEMA_ID,
)

PREVIOUS_VERSIONS: dict[str, dict[str, str]] = {
    PACKAGE_SCHEMA_ID: {
        PACKAGE_PREVIOUS_VERSION: (
            "b707afb6c51e4cd6033e44ed0cc0d5533b43dafd97686fa5f681d8a73bb14771"
        ),
    },
    SCAN_CONDITION_SCHEMA_ID: {
        SCAN_CONDITION_PREVIOUS_VERSION: (
            "d2439cfa1a66c88790db29cea218c276d9ce5edd2940068f132d9a689d751abc"
        ),
    },
}


def is_previous(schema_id: str, version: str) -> bool:
    """Whether ``version`` is an earlier version of ``schema_id`` that is still read."""
    return version in PREVIOUS_VERSIONS.get(schema_id, {})


def previous_export_problems(root: Path, unregistered: list[Path]) -> list[str]:
    """Findings for schema files no current family writes: unknown, or an earlier one changed."""
    pinned = {
        root / schema_id / f"{version}.schema.json": digest
        for schema_id, versions in PREVIOUS_VERSIONS.items()
        for version, digest in versions.items()
    }
    problems: list[str] = []
    for path in unregistered:
        if path not in pinned:
            problems.append(f"unregistered schema: {path}")
        elif hashlib.sha256(path.read_bytes()).hexdigest() != pinned[path]:
            problems.append(f"published schema of an earlier version changed: {path}")
    return problems
