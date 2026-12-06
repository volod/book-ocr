"""The book-specific evidence format kept by the review queue."""

from typing import Self

from pydantic import Field

from book_ocr.knowledge.core.contracts.evidence import EvidenceCore
from book_ocr.knowledge.core.contracts.evidence import EvidenceSpan as LocatedSpan


class EvidenceSpan(EvidenceCore):
    """One printed span: offsets in a projected document, its block, page, and vault anchor."""

    pdf_page: int = Field(ge=1)
    block_id: str = Field(min_length=1)
    vault_file: str = Field(min_length=1)
    vault_anchor: str = Field(min_length=1)

    @classmethod
    def from_located(cls, span: LocatedSpan) -> Self:
        page, note = span.page, span.note
        if page is None or note is None:
            raise ValueError("book review evidence needs both a page and a note locator")
        return cls(
            role=span.role,
            method=span.method,
            doc_id=span.doc_id,
            char_start=span.char_start,
            char_end=span.char_end,
            pdf_page=page.page,
            block_id=page.block_id,
            vault_file=note.file,
            vault_anchor=note.anchor,
        )
