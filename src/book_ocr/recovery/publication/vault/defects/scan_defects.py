"""Defects of the scan and of the book itself, found once per vault and shown where they bite.

The vault delivers what the scan holds and never drops, reorders, or silently repairs a page.
Where the scan holds a page twice, lacks pages, holds them out of order, or shows a page the
reader cannot trust, the reader is told at that point, in words, with a link to the right copy.
Each detector is conservative: it reports what the run's own evidence shows, and the wording
says "may" where the evidence is a measurement rather than a fact.
"""

import re
from itertools import pairwise
from statistics import median

from book_ocr.contracts.projection import RedistributionClass
from book_ocr.contracts.scan_condition import ScanCondition, ScanDefect
from book_ocr.contracts.structure import DocumentStructure
from book_ocr.recovery.publication.vault.constants import (
    DARK_PAGE_SHARE,
    DUPLICATE_MIN_WORDS,
    DUPLICATE_OVERLAP,
    DUPLICATE_SHINGLE,
    PARTIAL_PAGE_AREA,
)
from book_ocr.recovery.publication.vault.defects.sequence_defects import (
    heading_order,
    skipped_numbers,
)
from book_ocr.recovery.publication.vault.defects.types import (
    CONTENTS_MISSING,
    PrintedRange,
    defect,
    within,
)
from book_ocr.recovery.publication.vault.types import BookLoad, PageScan, RenderBlock

_WORD = re.compile(r"[a-z0-9]+")


def scan_condition(loaded: BookLoad, licence: RedistributionClass | None = None) -> ScanCondition:
    """The record of one loaded run: what the vault tells its reader and the projection carries."""
    found = scan_defects(loaded)
    counts: dict[str, int] = {}
    for item in found:
        counts[item.kind] = counts.get(item.kind, 0) + 1
    return ScanCondition(
        source_sha256=loaded.config.source.sha256,
        page_count=loaded.config.source.page_count,
        licence=licence,
        document_citation=_citation(loaded),
        counts=counts,
        defects=found,
    )


def _citation(loaded: BookLoad) -> str:
    if loaded.identity is None:
        raise ValueError("the scan condition names the result's citation; identify the run first")
    return loaded.identity.citation


def scan_defects(loaded: BookLoad) -> list[ScanDefect]:
    """Run every detector over one loaded book; the rows in PDF order."""
    duplicates = _duplicates(loaded.blocks)
    found = [defect("duplicate", page, other) for page, other in sorted(duplicates.items())]
    numbering = _numbering(loaded.structure, duplicates)
    gaps = skipped_numbers(
        [item for item in numbering if item.kind == "missing-pages"],
        loaded.structure,
        loaded.blocks,
    )
    order = [item for item in numbering if item.kind != "missing-pages"]
    found.extend([*gaps, *order])
    found.extend(_chapters(loaded.structure, [g for g in gaps if g.kind == "missing-pages"]))
    told = set(duplicates) | {item.pdf_page for item in order}
    found.extend(heading_order(loaded.structure, told))
    found.extend(_condition(loaded))
    # On one page, a gap reads before the chapter it swallowed: the order DefectKind lists.
    found.sort(key=ScanDefect.order)
    return found


def _duplicates(blocks: list[RenderBlock]) -> dict[int, int]:
    """PDF page to the earlier page holding the same text. A copy of a copy names the first."""
    words: dict[int, list[str]] = {}
    for block in blocks:
        words.setdefault(block.pdf_page, []).extend(_WORD.findall(block.text.lower()))
    shingles: dict[int, set[tuple[str, ...]]] = {}
    index: dict[tuple[str, ...], list[int]] = {}
    found: dict[int, int] = {}
    for page in sorted(words):
        tokens = words[page]
        if len(tokens) < DUPLICATE_MIN_WORDS:
            continue
        own = {
            tuple(tokens[i : i + DUPLICATE_SHINGLE])
            for i in range(len(tokens) - DUPLICATE_SHINGLE + 1)
        }
        counts: dict[int, int] = {}
        for shingle in own:
            for earlier in index.get(shingle, ()):
                counts[earlier] = counts.get(earlier, 0) + 1
        best = _best(own, counts, shingles)
        if best is not None:
            found[page] = found.get(best, best)
        shingles[page] = own
        for shingle in own:
            index.setdefault(shingle, []).append(page)
    return found


def _best(
    own: set[tuple[str, ...]], counts: dict[int, int], shingles: dict[int, set[tuple[str, ...]]]
) -> int | None:
    best: tuple[float, int] | None = None
    for earlier, shared in counts.items():
        overlap = shared / len(own | shingles[earlier])
        if overlap >= DUPLICATE_OVERLAP and (best is None or (overlap, -earlier) > best):
            best = (overlap, -earlier)
    return None if best is None else -best[1]


def _numbering(structure: DocumentStructure, duplicates: dict[int, int]) -> list[ScanDefect]:
    """Printed pages the scan lacks, and pages whose arabic folio runs backward or repeats.

    A gap names only numbers no page of the scan carries, so swapped pages are out of order,
    not missing. A duplicate's folio is the repeat's, already told.
    """
    numbered = [
        (page.pdf_page, int(page.printed))
        for page in structure.pages
        if page.scheme == "arabic" and page.printed and page.printed.isdigit()
    ]
    seen = {number for _pdf, number in numbered}
    found: list[ScanDefect] = []
    for before, current in pairwise(numbered):
        if current[0] not in duplicates:
            found.extend(_step(before, current, seen))
    return found


def _step(before: tuple[int, int], current: tuple[int, int], seen: set[int]) -> list[ScanDefect]:
    """What one folio says after the one before it: a gap, a repeat, a backward run, or none."""
    (before_pdf, previous), (pdf_page, number) = before, current
    if number > previous + 1:
        missing = [value for value in range(previous + 1, number) if value not in seen]
        return [defect("missing-pages", pdf_page, before_pdf, span) for span in _spans(missing)]
    if number == previous:
        return [defect("repeated-folio", pdf_page, before_pdf)]
    if number < previous:
        return [defect("out-of-order", pdf_page, before_pdf)]
    return []


def _spans(values: list[int]) -> list[PrintedRange]:
    """`[3, 4, 5, 9]` as `[(3, 5), (9, 9)]`."""
    spans: list[list[int]] = []
    for value in values:
        if spans and value == spans[-1][-1] + 1:
            spans[-1].append(value)
        else:
            spans.append([value])
    return [(run[0], run[-1]) for run in spans]


def _chapters(structure: DocumentStructure, gaps: list[ScanDefect]) -> list[ScanDefect]:
    """Chapters the contents lists that the scan lacks, or holds with no recognized heading."""
    first_pdf: dict[str, int] = {}
    for page in structure.pages:
        if page.printed and page.scheme == "arabic":
            first_pdf.setdefault(page.printed, page.pdf_page)
    found: list[ScanDefect] = []
    for printed, title in _contents_chapters(structure):
        number = int(printed)
        at = (number, number)
        gap = next((gap for gap in gaps if within(number, gap)), None)
        if gap is not None:
            found.append(
                defect("missing-chapter", gap.pdf_page, gap.other_pdf_page, at, title=title)
            )
        elif printed in first_pdf:
            found.append(defect("unrecognized-chapter", first_pdf[printed], None, at, title=title))
    return found


def _contents_chapters(structure: DocumentStructure) -> list[tuple[str, str]]:
    """(printed page, number and title) of each contents chapter that no heading matched."""
    found: list[tuple[str, str]] = []
    for conflict in structure.conflicts:
        number, printed = conflict.number.strip(), conflict.printed.strip()
        chapter = number and "." not in number and printed.isdigit()
        if conflict.kind == CONTENTS_MISSING and chapter:
            found.append((printed, f"{number} {conflict.contents_title}".strip()))
    return found


def _condition(loaded: BookLoad) -> list[ScanDefect]:
    """Blank, dark, partial, and turned pages, from the render and the page signals."""
    found = [defect("blank", block.pdf_page) for block in loaded.blocks if block.role == "blank"]
    found.extend(defect("turned", page) for page in sorted(loaded.turned))
    scans = loaded.scans
    if not scans:
        return found
    area = median(scan.width * scan.height for scan in scans.values())
    width = int(median(scan.width for scan in scans.values()))
    height = int(median(scan.height for scan in scans.values()))
    for page, scan in sorted(scans.items()):
        if scan.dark_share >= DARK_PAGE_SHARE:
            found.append(defect("dark", page, measure=f"{round(scan.dark_share * 100)}%"))
        if scan.width * scan.height < PARTIAL_PAGE_AREA * area:
            found.append(defect("partial", page, measure=_size(scan, width, height)))
    return found


def _size(scan: PageScan, width: int, height: int) -> str:
    return f"{scan.width}x{scan.height} px against {width}x{height} px"
