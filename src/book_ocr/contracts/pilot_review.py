"""Portable pilot-review inputs, per-page revisions, agent checks, and metadata-only acceptance.

The blind pre-draft, the agent's check of it against the scan, and the reviewer's revisions are
kept apart: each is its own file family in the review bundle and none rewrites another.
"""

from typing import Annotated, Final, Literal, Self

from pydantic import Field, model_validator

from book_ocr.contracts.base import ArtifactContract, JsonObject, StrictRow
from book_ocr.contracts.blocks import BlockKind

PILOT_REVIEW_MANIFEST: Final = "book-ocr.pilot-review"
PILOT_PAGE_REVISION: Final = "book-ocr.pilot-revision"
PILOT_REFERENCE_ACCEPTANCE: Final = "book-ocr.pilot-acceptance"
PILOT_AGENT_CHECK: Final = "book-ocr.pilot-agent-check"
PILOT_REVIEW_VERSION: Final = "1.0.0"
# 1.1.0 binds the agent check the reviewer saw on each page.
PILOT_ACCEPTANCE_VERSION: Final = "1.1.0"
PILOT_AGENT_CHECK_VERSION: Final = "1.0.0"

Sha256 = Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]


class AlternateReading(StrictRow):
    kind: BlockKind
    text: str
    region: dict[Literal["x0", "y0", "x1", "y1"], float]


class DraftNote(StrictRow):
    block_id: str
    flags: list[str] = Field(min_length=1)
    alternate: list[AlternateReading]


class PilotScanPage(StrictRow):
    id: str = Field(pattern=r"^p[0-9]+$")
    number: int = Field(ge=1)
    page_class: str
    orientation: int
    scan_sha256: Sha256
    notes: list[DraftNote]


class PilotReviewManifest(ArtifactContract):
    """The frozen scan, score-format pre-draft, and blind notes for the selected pages."""

    schema_id: Literal["book-ocr.pilot-review"]
    schema_version: Literal["1.0.0"]
    source_sha256: Sha256
    pilot_sha256: Sha256
    predraft_sha256: Sha256
    pages: list[PilotScanPage] = Field(min_length=1)

    @model_validator(mode="after")
    def _unique_pages(self) -> Self:
        if len({p.id for p in self.pages}) != len(self.pages):
            raise ValueError("review page IDs repeat")
        if len({p.number for p in self.pages}) != len(self.pages):
            raise ValueError("review PDF page numbers repeat")
        return self


class PilotPageRevision(ArtifactContract):
    """An append-only edit in the original scan frame, optionally accepted."""

    schema_id: Literal["book-ocr.pilot-revision"]
    schema_version: Literal["1.0.0"]
    page: JsonObject = Field(description="Score-format page draft, with optional incomplete edits.")
    reviewer: str
    accepted: bool
    saved_at: str | None


CheckField = Literal["text", "latex", "table", "figure_box", "caption_link", "flow", "printed_page"]
CHECK_FIELDS: tuple[str, ...] = (
    "text",
    "latex",
    "table",
    "figure_box",
    "caption_link",
    "flow",
    "printed_page",
)
Verdict = Literal["confirmed", "corrected", "unsure"]


class EvidenceRegion(StrictRow):
    """The scan region, in the original frame, that shows the corrected value."""

    x0: float = Field(ge=0)
    y0: float = Field(ge=0)
    x1: float
    y1: float


class FieldVerdict(StrictRow):
    """One field of one item checked against the scan. ``printed_page`` names no item."""

    item_id: str | None
    field: CheckField
    verdict: Verdict
    evidence: EvidenceRegion | None = None
    reason: str | None = None

    @model_validator(mode="after")
    def _verdict_is_supported(self) -> Self:
        if (self.field == "printed_page") != (self.item_id is None):
            raise ValueError("only the printed_page verdict names no item")
        if self.verdict == "corrected" and self.evidence is None:
            raise ValueError(f"{self.item_id} {self.field}: a correction names its evidence")
        if self.verdict == "unsure" and not (self.reason and self.reason.strip()):
            raise ValueError(f"{self.item_id} {self.field}: an unsure verdict gives its reason")
        return self


class PilotAgentCheck(ArtifactContract):
    """The agent's check of one pre-draft page against its scan: the checked page and verdicts.

    ``page`` is the pre-draft with the agent's corrections; it starts the reviewer's draft and
    never replaces the pre-draft file. ``predraft_sha256`` names the exact pre-draft it checked.
    """

    schema_id: Literal["book-ocr.pilot-agent-check"]
    schema_version: Literal["1.0.0"]
    page_id: str = Field(pattern=r"^p[0-9]+$")
    predraft_sha256: Sha256
    checker: str = Field(min_length=1)
    checked_at: str = Field(min_length=1)
    page: JsonObject = Field(description="Version 2 reference page after the agent's corrections.")
    verdicts: list[FieldVerdict]

    @model_validator(mode="after")
    def _one_verdict_per_field(self) -> Self:
        keys = [(verdict.item_id, verdict.field) for verdict in self.verdicts]
        if len(keys) != len(set(keys)):
            raise ValueError("an item field has more than one verdict")
        return self


class PilotPageAcceptance(StrictRow):
    pdf_page: int = Field(ge=1)
    reviewer: str = Field(min_length=1)
    accepted_at: str = Field(min_length=1)
    scan_sha256: Sha256
    page_sha256: Sha256
    revision: int = Field(ge=1)
    # The agent check revision on the page when it was accepted, or None when none was recorded.
    agent_check: int | None = Field(ge=1)


class PilotReferenceAcceptance(ArtifactContract):
    """The hashes and decisions that bind a score input to the reviewed scan and frozen pilot."""

    schema_id: Literal["book-ocr.pilot-acceptance"]
    schema_version: Literal["1.1.0"]
    source_sha256: Sha256
    pilot_sha256: Sha256
    predraft_sha256: Sha256
    reference_sha256: Sha256
    # Digest of every agent-check file in the bundle, or None when the agent recorded none.
    agent_check_sha256: Sha256 | None
    pages: list[PilotPageAcceptance] = Field(min_length=1)

    @model_validator(mode="after")
    def _unique_pages(self) -> Self:
        if len({p.pdf_page for p in self.pages}) != len(self.pages):
            raise ValueError("accepted PDF page numbers repeat")
        return self
