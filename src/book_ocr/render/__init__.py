"""The Obsidian reading vault rendered from a book-ocr run."""

from typing import TYPE_CHECKING

from book_ocr.support.lazy import lazy_exports

if TYPE_CHECKING:
    from book_ocr.render.build import RenderOptions, build_vault
    from book_ocr.render.ontology_metadata import OntologyProfile

__all__ = ["OntologyProfile", "RenderOptions", "build_vault"]

__getattr__ = lazy_exports(
    __name__,
    {
        "OntologyProfile": "book_ocr.render.ontology_metadata",
        "RenderOptions": "book_ocr.render.build",
        "build_vault": "book_ocr.render.build",
    },
)
