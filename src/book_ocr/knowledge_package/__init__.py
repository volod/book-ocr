"""The knowledge package of one recovered book, and its verified reader."""

from typing import TYPE_CHECKING

from book_ocr.support.lazy import lazy_exports

if TYPE_CHECKING:
    from book_ocr.knowledge_package.build import PackageResult, write_package
    from book_ocr.knowledge_package.verify import (
        KnowledgePackage,
        PackageError,
        read_package,
        verify_package,
    )

__all__ = [
    "KnowledgePackage",
    "PackageError",
    "PackageResult",
    "read_package",
    "verify_package",
    "write_package",
]

__getattr__ = lazy_exports(
    __name__,
    {
        "KnowledgePackage": "book_ocr.knowledge_package.verify",
        "PackageError": "book_ocr.knowledge_package.verify",
        "PackageResult": "book_ocr.knowledge_package.build",
        "read_package": "book_ocr.knowledge_package.verify",
        "verify_package": "book_ocr.knowledge_package.verify",
        "write_package": "book_ocr.knowledge_package.build",
    },
)
