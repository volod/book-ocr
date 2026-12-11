"""The scan condition: defects of the scan and of the printed book, as one record per projection.

The vault tells its reader at the point of each defect; this record tells a consumer the same
findings, from the same detectors, without the vault. It sits beside the projected documents as
`scan-condition-<source-sha256>.json`, one per source, since a corpus directory can hold several
books, and in a knowledge package as `corpus/scan-condition-<source-sha256>.json`. The projection
keeps what the scan holds, so a repeated page's text is still in the corpus: the record is how a
consumer counts it once, and how a citation of a printed page the scan lacks resolves to "not in
the scan" instead of to nothing.

Each row is met by a reader at `pdf_page`. `other_pdf_page` is the first copy of a duplicate, and
the page before a gap, skipped numbers, a chapter in a gap, a backward folio, or a repeated folio.
`printed_first` and `printed_last` are the printed range a gap or skipped numbers cover, or the
printed page a contents chapter names. A `missing-chapter` row shares its gap's PDF pages.

Version 1.1.0 adds `document_citation`, the citation of the result the record describes. A 1.0.0
record, which a 2.0.0 knowledge package holds, has none and still reads.
"""

from typing import Final, Literal, Self, get_args

from kn_ontology.contracts.taxonomy import SHA256_PATTERN
from pydantic import Field, model_validator

from book_ocr.contracts.base import ArtifactContract, StrictRow
from book_ocr.contracts.projection import RedistributionClass

SCAN_CONDITION_SCHEMA_ID: Final = "book-ocr.scan-condition"
SCAN_CONDITION_SCHEMA_VERSION: Final = "1.1.0"
# The earlier version a current reader still accepts.
SCAN_CONDITION_PREVIOUS_VERSION: Final = "1.0.0"
# The record's file name in a projection directory: one per source PDF.
SCAN_CONDITION_PREFIX: Final = "scan-condition-"
SCAN_CONDITION_SUFFIX: Final = ".json"
SCAN_CONDITION_NAME_PATTERN: Final = r"^scan-condition-[0-9a-f]{64}\.json$"

# In the order a reader meets them on one page: a gap reads before the chapter it swallowed.
DefectKind = Literal[
    "duplicate",
    "missing-pages",
    "skipped-numbers",
    "missing-chapter",
    "unrecognized-chapter",
    "out-of-order",
    "repeated-folio",
    "heading-order",
    "blank",
    "dark",
    "partial",
    "turned",
]
DEFECT_KINDS: tuple[DefectKind, ...] = get_args(DefectKind)
DEFECT_RANK: Final = {kind: index for index, kind in enumerate(DEFECT_KINDS)}
# Kinds that only inform: the page is read, nothing is lost or misplaced.
INFO_KINDS: frozenset[DefectKind] = frozenset({"blank", "turned", "skipped-numbers"})
Severity = Literal["warning", "info"]

# What each kind must name beyond its page.
_NEEDS_OTHER: frozenset[DefectKind] = frozenset(
    {
        "duplicate",
        "missing-pages",
        "skipped-numbers",
        "missing-chapter",
        "out-of-order",
        "repeated-folio",
    }
)
_NEEDS_PRINTED: frozenset[DefectKind] = frozenset(
    {"missing-pages", "skipped-numbers", "missing-chapter", "unrecognized-chapter"}
)
_NEEDS_TITLE: frozenset[DefectKind] = frozenset(
    {"missing-chapter", "unrecognized-chapter", "heading-order"}
)
_ONE_PRINTED: frozenset[DefectKind] = frozenset({"missing-chapter", "unrecognized-chapter"})


def scan_condition_name(source_sha256: str) -> str:
    """The record's file name for the source PDF with this SHA-256."""
    return f"{SCAN_CONDITION_PREFIX}{source_sha256}{SCAN_CONDITION_SUFFIX}"


def severity(kind: DefectKind) -> Severity:
    """`info` for a defect that loses nothing, else `warning`."""
    return "info" if kind in INFO_KINDS else "warning"


class ScanDefect(StrictRow):
    """One defect, met by the reader at `pdf_page`."""

    kind: DefectKind
    pdf_page: int = Field(ge=1)
    severity: Severity
    other_pdf_page: int | None = Field(default=None, ge=1)
    printed_first: int | None = Field(default=None, ge=0)
    printed_last: int | None = Field(default=None, ge=0)
    # A chapter's number and title as the contents prints them, or a heading as recognized.
    title: str = ""
    # A measurement the wording quotes: dark share, or `w x h against median`.
    measure: str = ""
    # The in-order section numbers before and after a heading out of order ("" at either end).
    section_before: str = ""
    section_after: str = ""

    @model_validator(mode="after")
    def _fields_fit_the_kind(self) -> Self:
        if self.severity != severity(self.kind):
            raise ValueError(f"{self.kind} is {severity(self.kind)}, not {self.severity}")
        named = self.other_pdf_page is not None
        if named != (self.kind in _NEEDS_OTHER):
            raise ValueError(f"{self.kind} on PDF {self.pdf_page}: other_pdf_page does not fit")
        if self.kind == "duplicate" and (self.other_pdf_page or 0) >= self.pdf_page:
            raise ValueError("a duplicate's first copy comes before it")
        printed = (self.printed_first, self.printed_last)
        has = printed != (None, None)
        if has != (self.kind in _NEEDS_PRINTED) or (has and None in printed):
            raise ValueError(f"{self.kind} on PDF {self.pdf_page}: printed range does not fit")
        first, last = self.printed_first or 0, self.printed_last or 0
        if last < first or (self.kind in _ONE_PRINTED and last != first):
            raise ValueError(f"{self.kind} on PDF {self.pdf_page}: printed range is reversed")
        if bool(self.title.strip()) != (self.kind in _NEEDS_TITLE):
            raise ValueError(f"{self.kind} on PDF {self.pdf_page}: title does not fit")
        return self

    def printed_span(self) -> str:
        """`527-565`, or `12` for one page; empty when the row names no printed page."""
        if self.printed_first is None:
            return ""
        if self.printed_first == self.printed_last:
            return str(self.printed_first)
        return f"{self.printed_first}-{self.printed_last}"

    def order(self) -> tuple[int, int]:
        """Where the row sorts: by page, then in the order a reader meets the kinds."""
        return (self.pdf_page, DEFECT_RANK[self.kind])


class ScanCondition(ArtifactContract):
    """`scan-condition-<source-sha256>.json`: every scan and book defect of one run, in order."""

    schema_id: Literal["book-ocr.scan-condition"] = SCAN_CONDITION_SCHEMA_ID
    schema_version: Literal["1.1.0", "1.0.0"] = SCAN_CONDITION_SCHEMA_VERSION
    kind: Literal["book-ocr-scan-condition"] = "book-ocr-scan-condition"
    source_sha256: str = Field(pattern=SHA256_PATTERN)
    # The citation of the result (1.1.0); a 1.0.0 record has none.
    document_citation: str | None = Field(default=None, min_length=1)
    # The source PDF's page count: no row may name a page past it.
    page_count: int = Field(ge=1)
    # Set by the projection; the vault's own copy has none.
    licence: RedistributionClass | None = None
    counts: dict[str, int] = Field(default_factory=dict)
    defects: list[ScanDefect] = Field(default_factory=list)

    @model_validator(mode="after")
    def _rows_agree(self) -> Self:
        for check in (_citation_problem, _listing_problem, _count_problem, _link_problem):
            problem = check(self)
            if problem:
                raise ValueError(problem)
        return self

    def at(self, pdf_page: int) -> list[ScanDefect]:
        """The defects a reader meets on one PDF page."""
        return [item for item in self.defects if item.pdf_page == pdf_page]


def _inside(chapter: ScanDefect, gap: ScanDefect) -> bool:
    same = (chapter.pdf_page, chapter.other_pdf_page) == (gap.pdf_page, gap.other_pdf_page)
    first, last = gap.printed_first or 0, gap.printed_last or 0
    return same and first <= (chapter.printed_first or 0) <= last


def _citation_problem(record: ScanCondition) -> str:
    current = record.schema_version == SCAN_CONDITION_SCHEMA_VERSION
    if current and record.document_citation is None:
        return f"a {SCAN_CONDITION_SCHEMA_VERSION} record names the result's document_citation"
    if not current and record.document_citation is not None:
        return f"a {record.schema_version} record has no document_citation"
    return ""


def _listing_problem(record: ScanCondition) -> str:
    orders = [item.order() for item in record.defects]
    if orders != sorted(orders):
        return "defects must be listed by PDF page, then in kind order"
    pages = [p for item in record.defects for p in (item.pdf_page, item.other_pdf_page) if p]
    if any(page > record.page_count for page in pages):
        return f"a defect names a page past the source's {record.page_count}"
    return ""


def _count_problem(record: ScanCondition) -> str:
    counted: dict[str, int] = {}
    for item in record.defects:
        counted[item.kind] = counted.get(item.kind, 0) + 1
    return "" if counted == record.counts else "defect counts do not add up over the rows"


def _link_problem(record: ScanCondition) -> str:
    """A duplicate names its first copy; a chapter in missing pages names the gap it is in."""
    copies = {item.pdf_page for item in record.defects if item.kind == "duplicate"}
    if any(item.kind == "duplicate" and item.other_pdf_page in copies for item in record.defects):
        return "a duplicate names a copy, not the first copy"
    gaps = [item for item in record.defects if item.kind == "missing-pages"]
    for item in record.defects:
        if item.kind == "missing-chapter" and not any(_inside(item, gap) for gap in gaps):
            return f"chapter {item.title} names no gap it falls in"
    return ""
