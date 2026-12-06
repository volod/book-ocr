"""Breaks in the book's own sequences: printed numbers the printer skipped, headings out of order.

Both look like a lost or misplaced page, and only one of them is. A folio gap is called skipped
numbers only when nothing could be lost: the scan holds no page between the two sides, the
contents lists nothing inside the gap, and the text visibly runs on across it. A heading is out of
the book's section order when it falls outside the longest increasing run of section numbers in
scan order; the run itself names which headings are the odd ones out, so one stray heading does
not make every later one look misplaced.
"""

import bisect
import re

from book_ocr.contracts.scan_condition import ScanDefect, severity
from book_ocr.contracts.structure import DocumentStructure, StructureNode
from book_ocr.recovery.publication.vault.constants import HEADING_TITLE_LIMIT
from book_ocr.recovery.publication.vault.defects.types import CONTENTS_MISSING, defect, within
from book_ocr.recovery.publication.vault.types import RenderBlock

_SECTION_NUMBER = re.compile(r"\d+(?:\.\d+)*")
_FLOWING = ("body", "unknown")
_SENTENCE_END = ".!?:;)\"'"


def skipped_numbers(
    gaps: list[ScanDefect], structure: DocumentStructure, blocks: list[RenderBlock]
) -> list[ScanDefect]:
    """`gaps` with each one the printer made, not the scan, turned into `skipped-numbers`."""
    listed = [
        int(conflict.printed)
        for conflict in structure.conflicts
        if conflict.kind == CONTENTS_MISSING and conflict.printed.strip().isdigit()
    ]
    pages: dict[int, list[RenderBlock]] = {}
    for block in blocks:
        if block.role in _FLOWING and block.text.strip():
            pages.setdefault(block.pdf_page, []).append(block)
    found: list[ScanDefect] = []
    for gap in gaps:
        before = gap.other_pdf_page
        adjacent = before is not None and gap.pdf_page == before + 1
        empty = not any(within(number, gap) for number in listed)
        if adjacent and empty and before is not None and _runs_on(pages, before, gap.pdf_page):
            skipped = {"kind": "skipped-numbers", "severity": severity("skipped-numbers")}
            found.append(ScanDefect.model_validate({**gap.model_dump(), **skipped}))
        else:
            found.append(gap)
    return found


def _runs_on(pages: dict[int, list[RenderBlock]], before: int, after: int) -> bool:
    """Whether the last text of `before` continues into the first text of `after`."""
    if not pages.get(before) or not pages.get(after):
        return False
    tail = max(pages[before], key=_reading).text.rstrip()
    head = min(pages[after], key=_reading).text.lstrip()
    if tail.endswith("-"):
        return True
    return tail[-1] not in _SENTENCE_END and head[:1].islower()


def _reading(block: RenderBlock) -> tuple[int, int]:
    return (block.reading_order, block.ordinal)


def heading_order(structure: DocumentStructure, skip: set[int]) -> list[ScanDefect]:
    """Numbered headings outside the longest increasing run of section numbers, in scan order.

    Headings on `skip` pages (duplicates, pages already out of order) are left out: the reader
    is told about those pages already.
    """
    nodes = sorted(
        (node for node in _walk(structure.hierarchy) if _numbered(node, skip)),
        key=lambda node: node.pdf_start,
    )
    keys = [tuple(int(part) for part in node.number.split(".")) for node in nodes]
    kept = _increasing(keys)
    found: list[ScanDefect] = []
    for index, node in enumerate(nodes):
        if index in kept:
            continue
        previous = max((k for k in kept if k < index), default=None)
        following = min((k for k in kept if k > index), default=None)
        title = f"{node.number} {node.title}".strip()[:HEADING_TITLE_LIMIT].rstrip()
        found.append(
            defect(
                "heading-order",
                node.pdf_start,
                title=title,
                between=(
                    nodes[previous].number if previous is not None else "",
                    nodes[following].number if following is not None else "",
                ),
            )
        )
    return found


def _walk(node: StructureNode) -> list[StructureNode]:
    found = [node]
    for child in node.children:
        found.extend(_walk(child))
    return found


def _numbered(node: StructureNode, skip: set[int]) -> bool:
    return bool(_SECTION_NUMBER.fullmatch(node.number)) and node.pdf_start not in skip


def _increasing(keys: list[tuple[int, ...]]) -> set[int]:
    """Indices of one longest strictly increasing subsequence of `keys`."""
    tails: list[tuple[int, ...]] = []
    ends: list[int] = []
    back = [-1] * len(keys)
    for index, key in enumerate(keys):
        slot = bisect.bisect_left(tails, key)
        if slot == len(tails):
            tails.append(key)
            ends.append(index)
        else:
            tails[slot] = key
            ends[slot] = index
        back[index] = ends[slot - 1] if slot else -1
    kept: set[int] = set()
    cursor = ends[-1] if ends else -1
    while cursor != -1:
        kept.add(cursor)
        cursor = back[cursor]
    return kept
