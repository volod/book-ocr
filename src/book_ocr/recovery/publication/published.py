"""The run as every publication reads it: its blocks and structure, and its current identity.

The vault, the corpus, the knowledge records, and the package name the book by the identity
record. Loading through here identifies a run whose record is missing or stale first, so every
artifact a publication writes carries the same citation.
"""

from dataclasses import replace
from pathlib import Path

from book_ocr.recovery.identity.current import current_identity
from book_ocr.recovery.publication.vault.load import load_book
from book_ocr.recovery.publication.vault.types import BookLoad


def published_book(run_dir: Path) -> BookLoad:
    """The run as publication reads it, with its current identity attached."""
    loaded = load_book(run_dir)
    return replace(loaded, identity=current_identity(run_dir, loaded))
