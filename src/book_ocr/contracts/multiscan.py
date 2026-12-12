"""Records of a multi-scan recovery: the comparison and the merge plan.

Two or more scans of one edition recover into separate runs. The comparison aligns their pages
into slots -- one printed page, or one unnumbered page matched by its text -- ranks the
candidates of each slot, and relates every pair of scans by their identity records. The merge
plan names the page each merged PDF page was copied from and the citations of its inputs. The
approval of a result is `scan_approval.py`. Paths in these records are host-local: the records
stay beside the runs.
"""

from typing import Final, Literal, Self

from pydantic import Field, model_validator

from book_ocr.contracts.base import ArtifactContract, StrictRow
from book_ocr.contracts.identity import IdentityLevel, RelationKind

COMPARISON_SCHEMA_ID: Final = "book-ocr.scan-comparison"
MERGE_PLAN_SCHEMA_ID: Final = "book-ocr.merge-plan"
MULTISCAN_SCHEMA_VERSION: Final = "1.0.0"
# Relations under which two inputs are not one edition: a merge refuses them without an override.
REFUSED_RELATIONS: Final[frozenset[str]] = frozenset({"other-edition", "conflict"})
_SHA = r"^[0-9a-f]{64}$"

Action = Literal["use", "merge"]


class ScanSummary(StrictRow):
    """One input scan, as the comparison read it."""

    scan: int = Field(ge=0)
    label: str = Field(min_length=1)
    run_dir: str = Field(min_length=1)
    source_sha256: str = Field(pattern=_SHA)
    citation: str = Field(min_length=1)
    identity_level: IdentityLevel
    pdf_pages: int = Field(ge=1)
    slots_held: int = Field(ge=0)
    # Slots this scan holds that another scan holds too; few means another edition or a supplement.
    shared_slots: int = Field(ge=0)
    duplicates: int = Field(ge=0)
    failed_pages: int = Field(ge=0)
    blank_pages: int = Field(ge=0)
    dark_pages: int = Field(ge=0)
    partial_pages: int = Field(ge=0)
    turned_pages: int = Field(ge=0)
    content_words: int = Field(ge=0)
    uncertain_spans: int = Field(ge=0)
    uncertain_per_1000_words: float = Field(ge=0)
    open_review_items: int = Field(ge=0)
    # Printed pages other scans hold and this one lacks, as ranges ("6-8"), and unnumbered slots.
    lacks: list[str] = Field(default_factory=list)
    lacks_unnumbered: int = Field(ge=0)
    unique_slots: int = Field(ge=0)
    unique_content_slots: int = Field(ge=0)
    wins: int = Field(ge=0)
    ties: int = Field(ge=0)


class SlotCandidate(StrictRow):
    """One scan's page for one slot, with the readings it was ranked on."""

    scan: int = Field(ge=0)
    pdf_page: int = Field(ge=1)
    copy_of: int | None = Field(default=None, ge=1)
    failed: bool
    coverage: str = Field(min_length=1)
    words: int = Field(ge=0)
    uncertain: int = Field(ge=0)
    defects: list[str] = Field(default_factory=list)


class ComparisonSlot(StrictRow):
    """One page of the edition: its key, every scan's candidates, and the winner."""

    slot_id: str = Field(min_length=1)
    position: int = Field(ge=0)
    printed: str | None = None
    scheme: str = Field(min_length=1)
    candidates: list[SlotCandidate] = Field(min_length=1)
    winner: int = Field(ge=0)
    # True when the winner beat a runner-up of another scan on a quality reading, not a tie-break.
    decided: bool
    reason: str = Field(min_length=1)

    @model_validator(mode="after")
    def _winner_is_a_candidate(self) -> Self:
        if self.winner >= len(self.candidates):
            raise ValueError(f"slot {self.slot_id}: winner {self.winner} is not a candidate")
        return self


class SlotConflict(StrictRow):
    """Two pages that share a printed number but not their text."""

    printed: str = Field(min_length=1)
    scan: int = Field(ge=0)
    pdf_page: int = Field(ge=1)
    other_scan: int = Field(ge=0)
    other_pdf_page: int = Field(ge=1)
    similarity: float = Field(ge=0, le=1)


class ScanRelation(StrictRow):
    """How two input scans relate by their identity records, and the numbers behind it."""

    scan: int = Field(ge=0)
    other_scan: int = Field(ge=0)
    relation: RelationKind
    reason: str = Field(min_length=1)
    shared_tokens: int = Field(ge=0)
    # Anchor Jaccard; None when either result has too few anchors to measure.
    jaccard: float | None = Field(default=None, ge=0, le=1)
    shared_isbns: list[str] = Field(default_factory=list)

    @property
    def refused(self) -> bool:
        """True when the two scans are not one edition, so a merge needs an override."""
        return self.relation in REFUSED_RELATIONS


class Contribution(StrictRow):
    """What one scan supplies to a merge."""

    scan: int = Field(ge=0)
    slots: int = Field(ge=0)
    printed: list[str] = Field(default_factory=list)
    unnumbered: int = Field(ge=0)


class Recommendation(StrictRow):
    """Use one scan, or merge; with the statement a reader checks against the counts."""

    action: Action
    scan: int = Field(ge=0)
    summary: str = Field(min_length=1)
    contributions: list[Contribution] = Field(default_factory=list)


class ScanComparison(ArtifactContract):
    """`scan-comparison.json`: the aligned slots of two or more scans and the recommendation."""

    schema_id: Literal["book-ocr.scan-comparison"]
    schema_version: Literal["1.0.0"]
    kind: Literal["book-ocr-scan-comparison"]
    scans: list[ScanSummary] = Field(min_length=2)
    slots: list[ComparisonSlot] = Field(min_length=1)
    conflicts: list[SlotConflict] = Field(default_factory=list)
    missing_everywhere: list[str] = Field(default_factory=list)
    relations: list[ScanRelation] = Field(min_length=1)
    recommendation: Recommendation


class MergeInput(StrictRow):
    """One input run of a merge."""

    scan: int = Field(ge=0)
    label: str = Field(min_length=1)
    run_dir: str = Field(min_length=1)
    source_sha256: str = Field(pattern=_SHA)
    citation: str = Field(min_length=1)


class MergedPage(StrictRow):
    """One page of the merged PDF and the page it was copied from."""

    merged_page: int = Field(ge=1)
    slot_id: str = Field(min_length=1)
    printed: str | None = None
    scan: int = Field(ge=0)
    source_sha256: str = Field(pattern=_SHA)
    pdf_page: int = Field(ge=1)
    reason: str = Field(min_length=1)


class MergePlan(ArtifactContract):
    """`merge-plan.json`: the provenance of every merged page, and the run that recovered them."""

    schema_id: Literal["book-ocr.merge-plan"]
    schema_version: Literal["1.0.0"]
    kind: Literal["book-ocr-merge-plan"]
    inputs: list[MergeInput] = Field(min_length=2)
    pages: list[MergedPage] = Field(min_length=1)
    merged_sha256: str = Field(pattern=_SHA)
    missing_everywhere: list[str] = Field(default_factory=list)
    relations: list[ScanRelation] = Field(min_length=1)
    # Why the operator merged inputs that are not one edition; empty when none were refused.
    override_reason: str = ""
    run_dir: str | None = None
    # Recognition stages copied from an input run, and those that ran again.
    reused_stages: int = Field(default=0, ge=0)
    recomputed_stages: int = Field(default=0, ge=0)

    @model_validator(mode="after")
    def _pages_in_order(self) -> Self:
        if [page.merged_page for page in self.pages] != list(range(1, len(self.pages) + 1)):
            raise ValueError("merged pages must be numbered 1..n in order")
        if any(row.refused for row in self.relations) and not self.override_reason.strip():
            raise ValueError("inputs that are not one edition are merged only with a stated reason")
        return self
