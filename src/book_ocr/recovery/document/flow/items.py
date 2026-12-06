"""Name each run's item kind, and keep a figure or a table with the caption beside it.

A body run is a passage unless it opens as a footnote, a list entry, the
column's index line, a caption the inventory numbers, a speck at the page edge,
or a label inside a figure, a table, or a box. A figure and a caption that are neighbours on one page are
one item, and so are a table and a neighbouring caption that names a table.
"""

import re

from book_ocr.recovery.document.flow.constants import FURNITURE_ROLES, MARKER_ROLES
from book_ocr.recovery.document.flow.geometry import Box, inside, visual_boxes
from book_ocr.recovery.document.flow.lines import (
    at_edge,
    bullet,
    caption_line,
    footnote,
    index_line,
    line_runs,
)
from book_ocr.recovery.document.flow.types import FlowBlock, FlowItem

_TABLE_CAPTION = re.compile(r"(?i)^\s*tab(?:le|\.)")
_DIRECT = {
    "heading": "heading",
    "formula": "formula",
    "table": "table",
    "figure": "figure",
    "caption": "caption",
    "footnote": "footnote",
    "unknown": "aside",
}


def base_items(blocks: list[FlowBlock], turned: frozenset[int] = frozenset()) -> list[FlowItem]:
    """One item per run, then each figure or table bound to its neighbouring caption."""
    visuals = visual_boxes(blocks)
    runs = line_runs(blocks, turned)
    items = [FlowItem(_kind(blocks, run, visuals), (tuple(run),)) for run in runs]
    return _pairs(blocks, items)


def _kind(blocks: list[FlowBlock], run: list[int], visuals: dict[int, list[Box]]) -> str:
    block = blocks[run[0]]
    if block.role == "body":
        return _body_kind(block, visuals.get(block.pdf_page, []))
    if block.role in FURNITURE_ROLES:
        return "furniture"
    if block.role in MARKER_ROLES:
        return "marker"
    return _DIRECT.get(block.role, "aside")


def _body_kind(block: FlowBlock, visuals: list[Box]) -> str:
    """A body line that is not running text: a footnote, a speck, a caption, a label, a list."""
    if footnote(block.text):
        return "footnote"
    if at_edge(block):
        # A speck at the page's side edge is scan noise: passed like furniture.
        return "furniture"
    numbered = block.number is not None and block.number[0] in ("figure", "table")
    if numbered or caption_line(block.text):
        # A line engine labels a caption body; its number or its opening shows what it is.
        return "caption"
    if inside(block, visuals) or index_line(block.text):
        # Text read inside a figure, a table, or a box is a label, not running text.
        return "aside"
    return "list" if bullet(block.text) else "passage"


def _pairs(blocks: list[FlowBlock], items: list[FlowItem]) -> list[FlowItem]:
    bound: list[FlowItem] = []
    index = 0
    while index < len(items):
        nxt = items[index + 1] if index + 1 < len(items) else None
        kind = _pair_kind(blocks, items[index], nxt) if nxt is not None else None
        if kind is not None and nxt is not None:
            bound.append(FlowItem(kind, (items[index].members + nxt.members,)))
            index += 2
        else:
            bound.append(items[index])
            index += 1
    return bound


def _pair_kind(blocks: list[FlowBlock], left: FlowItem, right: FlowItem) -> str | None:
    kinds = {left.kind, right.kind}
    if "caption" not in kinds or len(kinds) != 2:
        return None
    if blocks[left.members[0]].pdf_page != blocks[right.members[0]].pdf_page:
        return None
    caption = left if left.kind == "caption" else right
    asset = right if caption is left else left
    if asset.kind == "figure" and not _names_table(blocks[caption.members[0]]):
        return "figure"
    if asset.kind == "table" and _names_table(blocks[caption.members[0]]):
        return "table"
    return None


def _names_table(block: FlowBlock) -> bool:
    if block.number is not None:
        return block.number[0] == "table"
    return _TABLE_CAPTION.match(block.text) is not None
