"""The retrieval corpus rendered from a book-ocr ledger."""

from typing import TYPE_CHECKING

from book_ocr.support.lazy import lazy_exports

if TYPE_CHECKING:
    from book_ocr.recovery.publication.projection.build import ProjectionResult, project_corpus

__all__ = ["ProjectionResult", "project_corpus"]

__getattr__ = lazy_exports(
    __name__,
    {
        "ProjectionResult": "book_ocr.recovery.publication.projection.build",
        "project_corpus": "book_ocr.recovery.publication.projection.build",
    },
)
