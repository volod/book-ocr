"""The Obsidian reading vault rendered from a book-ocr run."""

from typing import TYPE_CHECKING

from book_ocr.support.lazy import lazy_exports

if TYPE_CHECKING:
    from book_ocr.knowledge.vault.metadata import OntologyProfile
    from book_ocr.recovery.publication.vault.build import RenderOptions, build_vault

__all__ = ["OntologyProfile", "RenderOptions", "build_vault"]

__getattr__ = lazy_exports(
    __name__,
    {
        "OntologyProfile": "book_ocr.knowledge.vault.metadata",
        "RenderOptions": "book_ocr.recovery.publication.vault.build",
        "build_vault": "book_ocr.recovery.publication.vault.build",
    },
)
