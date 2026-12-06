"""Where a join's two fragments sit on the page, and what lies between them.

A column turn leaves the foot of one column for the head of the next, so the
open passage must have no body text below it in its column and the tail none
above it, and the tail must line up with the lines below it in its column. Text
inside a diagram the layout missed fails those tests. An
interruption must sit between the fragments: below the head in its column or
above the tail in its column, or both when they share a column.
"""

from book_ocr.recovery.document.flow.constants import COLUMN_ALIGN
from book_ocr.recovery.document.flow.lines import footnote, index_line, region_pages
from book_ocr.recovery.document.flow.types import FlowBlock

Box = tuple[float, float, float, float]
_VISUAL_ROLES = frozenset({"figure", "table", "unknown"})


class PageText:
    """The body text blocks of each page, for the column foot and head tests."""

    def __init__(self, blocks: list[FlowBlock], turned: frozenset[int] = frozenset()) -> None:
        self._blocks = blocks
        self._turned = turned
        self._regions = region_pages(blocks)
        self._by_page: dict[int, list[int]] = {}
        for index, block in enumerate(blocks):
            if _text_line(block):
                self._by_page.setdefault(block.pdf_page, []).append(index)

    def regions(self, block: FlowBlock) -> bool:
        """The block is a paragraph region, or its page is read as regions, not lines."""
        return block.paragraph or block.pdf_page in self._regions

    def turned(self, block: FlowBlock) -> bool:
        """The block's page was scanned turned, so its geometry is not in reading frame."""
        return block.pdf_page in self._turned

    def foot(self, index: int) -> bool:
        """No body text sits below this block in its column."""
        block = self._blocks[index]
        assert block.box is not None
        reach = block.box[1] + _half(block.box)
        return not any(
            other != index and _overlaps(box, block.box) and box[1] > reach
            for other, box in self._boxes(block.pdf_page)
        )

    def head(self, index: int) -> bool:
        """No body text sits above this block in its column."""
        block = self._blocks[index]
        assert block.box is not None
        reach = block.box[1] - _half(block.box)
        return not any(
            other != index and _overlaps(box, block.box) and box[1] < reach
            for other, box in self._boxes(block.pdf_page)
        )

    def aligned(self, index: int) -> bool:
        """The block's left edge lines up with a body line below it in its column, if any."""
        block = self._blocks[index]
        assert block.box is not None
        below = [
            box
            for other, box in self._boxes(block.pdf_page)
            if other != index and _overlaps(box, block.box) and box[1] > block.box[3]
        ]
        reach = block.page_width * COLUMN_ALIGN
        return not below or any(abs(box[0] - block.box[0]) <= reach for box in below)

    def _boxes(self, page: int) -> list[tuple[int, Box]]:
        found: list[tuple[int, Box]] = []
        for index in self._by_page.get(page, []):
            box = self._blocks[index].box
            if box is not None:
                found.append((index, box))
        return found


def between(block: FlowBlock, last: FlowBlock, first: FlowBlock, turn: bool) -> bool:
    """The block sits in the text's way: below the head in its column, or above the tail."""
    if block.box is None or last.box is None or first.box is None:
        return False
    below_head = (
        block.pdf_page == last.pdf_page
        and _overlaps(block.box, last.box)
        and block.box[1] >= last.box[1]
    )
    above_tail = (
        block.pdf_page == first.pdf_page
        and _overlaps(block.box, first.box)
        and block.box[3] <= first.box[3]
    )
    return (below_head or above_tail) if turn else (below_head and above_tail)


def visual_boxes(blocks: list[FlowBlock]) -> dict[int, list[Box]]:
    """Each page's figure, table, and boxed regions."""
    found: dict[int, list[Box]] = {}
    for block in blocks:
        if block.role in _VISUAL_ROLES and block.box is not None:
            found.setdefault(block.pdf_page, []).append(block.box)
    return found


def inside(block: FlowBlock, boxes: list[Box]) -> bool:
    """The block's centre lies inside one of ``boxes``."""
    if block.box is None:
        return False
    x = (block.box[0] + block.box[2]) / 2
    y = (block.box[1] + block.box[3]) / 2
    return any(box[0] <= x <= box[2] and box[1] <= y <= box[3] for box in boxes)


def _text_line(block: FlowBlock) -> bool:
    text = block.text.strip()
    # A caption is printed text in its column too: a caption line above a tail means the tail
    # is not that column's head.
    if block.role not in ("body", "caption") or block.box is None or not text:
        return False
    return not (footnote(text) or index_line(text))


def _half(box: Box) -> float:
    return max(box[3] - box[1], 1.0) / 2


def _overlaps(box: Box, other: Box) -> bool:
    return box[0] < other[2] and other[0] < box[2]
