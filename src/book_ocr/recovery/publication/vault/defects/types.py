"""How the detectors build a scan-condition row, and the structure conflict they read."""

from book_ocr.contracts.scan_condition import DefectKind, ScanDefect, severity

# The structure conflict for a contents entry no heading matched: a chapter or section the
# contents promises that the scan may lack.
CONTENTS_MISSING = "contents-without-heading"
# A printed range, first and last page; one page is (n, n).
PrintedRange = tuple[int, int]


def defect(
    kind: DefectKind,
    pdf_page: int,
    other: int | None = None,
    printed: PrintedRange | None = None,
    *,
    title: str = "",
    measure: str = "",
    between: tuple[str, str] = ("", ""),
) -> ScanDefect:
    """One row, its severity taken from its kind."""
    first, last = printed if printed is not None else (None, None)
    return ScanDefect(
        kind=kind,
        pdf_page=pdf_page,
        severity=severity(kind),
        other_pdf_page=other,
        printed_first=first,
        printed_last=last,
        title=title,
        measure=measure,
        section_before=between[0],
        section_after=between[1],
    )


def within(number: int, row: ScanDefect) -> bool:
    """Whether printed page `number` falls in the printed range `row` names."""
    if row.printed_first is None or row.printed_last is None:
        return False
    return row.printed_first <= number <= row.printed_last


def defects_at(defects: tuple[ScanDefect, ...], pdf_page: int) -> list[ScanDefect]:
    """The defects a reader meets on one PDF page."""
    return [item for item in defects if item.pdf_page == pdf_page]
