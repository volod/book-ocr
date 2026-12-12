"""Infer `metadata/document_structure.json` from the block ledgers of one run."""

import logging
from collections import defaultdict
from pathlib import Path

from book_ocr.contracts.structure import (
    FOLIO_BREAK,
    STRUCTURE_KIND,
    STRUCTURE_SCHEMA_ID,
    STRUCTURE_SCHEMA_VERSION,
    DocumentStructure,
    NumberScheme,
    StructureConflict,
)
from book_ocr.recovery.document.structure.folios.folio_chain import FolioBreak
from book_ocr.recovery.document.structure.folios.furniture import (
    furniture_numbers,
    header_spans,
    page_hits,
)
from book_ocr.recovery.document.structure.folios.numbering import page_numbering
from book_ocr.recovery.document.structure.hierarchy.anchors import anchor_headings
from book_ocr.recovery.document.structure.hierarchy.contents import contents_entries, contents_pages
from book_ocr.recovery.document.structure.hierarchy.headings import headings_of
from book_ocr.recovery.document.structure.hierarchy.previews import drop_previews
from book_ocr.recovery.document.structure.inventory import inventory_of
from book_ocr.recovery.document.structure.io import structure_path, write_structure
from book_ocr.recovery.document.structure.lines import Line, load_lines
from book_ocr.recovery.document.structure.tree import build_hierarchy
from book_ocr.recovery.pipeline.config import read_config
from book_ocr.recovery.review.settled import terminal_failure

_LOG = logging.getLogger(__name__)


def infer_structure(
    lines: list[Line], pages: list[int], page_count: int, source_sha256: str
) -> DocumentStructure:
    """The structure of these pages. `lines` may be empty; every page is still mapped."""
    grouped = _grouped(lines, pages)
    toc = contents_pages(grouped)
    contents = set(toc)
    hits = page_hits(lines)
    numbering = page_numbering(pages, hits, page_count, contents)
    mapping = numbering.pages
    printed_of = {page.pdf_page: page.printed for page in mapping}
    number_ids = furniture_numbers(hits, numbering.accepted)
    headers = header_spans(lines, number_ids, pages)
    header_ids = {block_id for span in headers for block_id in span.block_ids}
    entries = contents_entries(grouped, contents)
    furniture = number_ids | header_ids
    headings = headings_of(grouped, contents, furniture)
    # Chapters first, so their opening outlines can be told apart; then the sections an outline
    # line stood in for.
    headings = anchor_headings(grouped, headings, entries, printed_of, furniture)
    headings = drop_previews(headings, entries, printed_of)
    headings = anchor_headings(grouped, headings, entries, printed_of, furniture)
    hierarchy, conflicts = build_hierarchy(pages, headings, entries, headers, printed_of)
    return DocumentStructure(
        schema_id=STRUCTURE_SCHEMA_ID,
        schema_version=STRUCTURE_SCHEMA_VERSION,
        kind=STRUCTURE_KIND,
        source_sha256=source_sha256,
        pages=mapping,
        ambiguous_folios=numbering.ambiguous,
        headers=headers,
        hierarchy=hierarchy,
        inventory=inventory_of(lines, printed_of),
        conflicts=[*conflicts, *(_break_conflict(*item) for item in numbering.breaks)],
        contents_pages=toc,
    )


def _break_conflict(scheme: NumberScheme, found: FolioBreak) -> StructureConflict:
    """A recorded break: which printed pages the scan lacks, or which it reads a second time."""
    before, after = found.before, found.after
    step = (
        f"{scheme} printed numbers go from {before.value} on PDF {before.pdf} "
        f"to {after.value} on PDF {after.pdf}"
    )
    if found.kind == "missing":
        lacking = (after.value - before.value) - (after.pdf - before.pdf)
        detail = f"{step}: the scan lacks {lacking} printed pages there"
    else:
        detail = f"{step}: the scan repeats printed pages it read before"
    return StructureConflict(
        kind=FOLIO_BREAK, printed=str(after.value), pdf_page=after.pdf, detail=detail
    )


def build_structure(run_dir: Path) -> DocumentStructure:
    """Write the structure of a run.

    A page that has not finished is refused. A page whose recognition failed
    terminally is included, with no lines.
    """
    config = read_config(run_dir)
    lines, missing = load_lines(run_dir, config)
    unfinished = [pid for pid in missing if not terminal_failure(run_dir, pid)]
    if unfinished:
        raise ValueError(f"block ledger has not finished for {_brief(unfinished)}")
    structure = infer_structure(
        lines, list(config.pages), config.source.page_count, config.source.sha256
    )
    write_structure(structure_path(run_dir), structure)
    _LOG.info(
        "[book-structure] %s pages, %s conflicts, %s inventory",
        len(structure.pages),
        len(structure.conflicts),
        len(structure.inventory),
    )
    return structure


def _grouped(lines: list[Line], pages: list[int]) -> list[tuple[int, list[Line]]]:
    by_page: dict[int, list[Line]] = defaultdict(list)
    for line in lines:
        by_page[line.pdf_page].append(line)
    return [(pdf, by_page.get(pdf, [])) for pdf in pages]


def _brief(page_ids: list[str]) -> str:
    shown = ", ".join(page_ids[:8])
    extra = f" (+{len(page_ids) - 8})" if len(page_ids) > 8 else ""
    return f"{shown}{extra}"
