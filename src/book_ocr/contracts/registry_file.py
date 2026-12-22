"""The published key registry manifest: the file behind a package's `key_registry_sha256`.

The file holds the snapshot's canonical bytes and nothing else, so its SHA-256 is the digest a
package pins. A consumer that does not install book-ocr loads it with kn-ontology's
`Registry.read`.
"""

from pathlib import Path
from typing import Final

from book_ocr.contracts.keys import REGISTRY

REGISTRY_FILE: Final = "registry/key-registry.json"


def registry_problems(root: Path) -> list[str]:
    """A missing or drifted registry manifest below the project ``root``."""
    path = root / REGISTRY_FILE
    if not path.is_file():
        return [f"missing key registry manifest: {path}"]
    if path.read_bytes() != REGISTRY.canonical():
        return [f"key registry manifest drift: {path}"]
    return []


def write_registry(root: Path) -> None:
    path = root / REGISTRY_FILE
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(REGISTRY.canonical())
