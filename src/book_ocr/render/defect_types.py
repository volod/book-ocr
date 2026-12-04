"""The record of one scan defect, shared by the detectors, the context, and the wording."""

from dataclasses import dataclass
from typing import Literal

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
# The structure conflict for a contents entry no heading matched: a chapter or section the
# contents promises that the scan may lack.
CONTENTS_MISSING = "contents-without-heading"
# Kinds that only inform: the page is read, nothing is lost or misplaced.
INFO_KINDS: frozenset[DefectKind] = frozenset({"blank", "turned", "skipped-numbers"})


@dataclass(frozen=True, slots=True)
class ScanDefect:
    """One defect, met by the reader at `pdf_page`."""

    kind: DefectKind
    pdf_page: int
    # The first copy of a duplicate, or the page before a gap or a backward jump.
    other: int | None = None
    # A printed range (`527-565`) or the printed page a contents entry names.
    printed: str = ""
    # A chapter's number and title as the contents prints them, or a heading as recognized.
    title: str = ""
    # A measurement the wording quotes: dark share, or `w x h against median`.
    measure: str = ""
    # The in-order headings before and after a heading out of order ("" at either end).
    between: tuple[str, str] = ("", "")


@dataclass(frozen=True, slots=True)
class ScanDefects:
    """Every defect of one vault, in PDF order."""

    items: tuple[ScanDefect, ...] = ()

    def at(self, pdf_page: int) -> list[ScanDefect]:
        """The defects a reader meets on one PDF page."""
        return [item for item in self.items if item.pdf_page == pdf_page]
