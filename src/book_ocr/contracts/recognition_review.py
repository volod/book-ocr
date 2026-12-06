"""Evidence and verdicts for the queue's advisory recognition cross-check."""

from typing import Literal, Self

from pydantic import Field, model_validator

from book_ocr.contracts.base import StrictRow
from book_ocr.contracts.review_evidence import EvidenceSpan
from book_ocr.knowledge.core.contracts.taxonomy import MAPPING_ID_PATTERN

FlagReason = Literal[
    "mapping-gap", "index-term-absent", "near-miss", "acronym-expansion", "symbol-unit"
]
FlagVerdict = Literal["confirmed", "rejected"]
FLAG_ID = r"^lex-[0-9a-f]{64}$"


class RecognitionFlag(StrictRow):
    entry_id: str = Field(pattern=FLAG_ID)
    reason: FlagReason
    observed: str = Field(min_length=1)
    expected: str = Field(min_length=1)
    evidence: list[EvidenceSpan] = Field(min_length=1)
    target_page: int | None = Field(default=None, ge=1)
    confusion: str | None = None
    mapping_id: str | None = Field(default=None, pattern=MAPPING_ID_PATTERN)

    @property
    def pdf_page(self) -> int:
        return self.evidence[0].pdf_page


class RecognitionReviewEntry(RecognitionFlag):
    pdf_link: str = Field(min_length=1)
    crop: str | None = None
    verdict: FlagVerdict | Literal[""] = ""

    @model_validator(mode="after")
    def _evidence_link(self) -> Self:
        if not self.pdf_link.endswith(f"#page={self.pdf_page}"):
            raise ValueError("recognition flag must link its primary evidence page")
        return self
