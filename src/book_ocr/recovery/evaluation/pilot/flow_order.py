"""Order a page's pre-draft blocks into the items of the flow builder the vault and corpus read.

The pre-draft is a version 2 reference page: a passage the builder joins is one item holding its
fragments, in flow order. The flow is built over the layout regions alone, as the vault reads a
layout run. A line no region owns -- a stray mark at the scan's edge, a figure label, text the
layout reading missed -- stays its own item behind the region the merge placed it after: it is
shown to the reviewer, but its box does not take part in the column foot and head tests that
decide a join. A cited table, figure, or formula follows its citing passage. A join or a move the
builder could not settle is a note for the reviewer.
"""

from typing import Any

from book_ocr.recovery.document.flow.constants import JOIN_UNCLEAR, PLACEMENT_UNCLEAR
from book_ocr.recovery.document.flow.page import PageBlock, lone_kind, page_flow
from book_ocr.recovery.document.flow.types import FlowItem

_MOVED = "Moved after the passage that cites it."
_FLAG_TEXT = {
    JOIN_UNCLEAR: "Check whether the next passage continues this one.",
    PLACEMENT_UNCLEAR: "Check where this item belongs: another item shares its number.",
}
_CONTEXT = frozenset({"figure", "table", "unknown"})


def flow_order(
    blocks: list[dict[str, Any]],
    notes: list[dict[str, Any]],
    finished: list[bool],
    width: float | None,
    *,
    turned: bool = False,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]]:
    """Blocks and their aligned notes in flow order, and the items that hold them.

    ``finished`` marks a block drafted from a whole layout region: like a ledger region, it joins
    the next block only across a hyphen or a column, page, or interruption. A page with no region
    is read from its lines. ``turned`` is a page scanned upside down or sideways, where nothing
    joins or moves. Each item is ``{"item_id", "kind", "block_ids"}``.
    """
    page = [_page_block(block, done) for block, done in zip(blocks, finished, strict=True)]
    regions = [index for index, done in enumerate(finished) if done] or list(range(len(page)))
    items = [
        _as_input(item, regions)
        for item in page_flow([page[index] for index in regions], width, turned=turned)
    ]
    groups = _with_loose(items, _loose_items(page, regions, width), regions)
    spans: list[dict[str, Any]] = []
    order: list[int] = []
    for number, (kind, item) in enumerate(groups, start=1):
        _annotate(item, notes)
        order.extend(item.members)
        spans.append(
            {
                "item_id": f"i{number:04d}",
                "kind": kind,
                "block_ids": [blocks[index]["block_id"] for index in item.members],
            }
        )
    ordered = [blocks[index] for index in order]
    for position, block in enumerate(ordered):
        block["reading_order"] = position
    return ordered, [notes[index] for index in order], spans


def _as_input(item: FlowItem, regions: list[int]) -> FlowItem:
    """The item with its members renumbered from the region list to the page's block list."""
    runs = tuple(tuple(regions[member] for member in run) for run in item.runs)
    return FlowItem(item.kind, runs, item.joins, item.moved, item.flags)


def _loose_items(page: list[PageBlock], regions: list[int], width: float | None) -> list[FlowItem]:
    """Each line no region owns as its own item, its kind read beside the page's visuals."""
    chosen = set(regions)
    context = [page[index] for index in regions if page[index].kind in _CONTEXT]
    return [
        FlowItem(lone_kind(block, context, width), ((index,),))
        for index, block in enumerate(page)
        if index not in chosen
    ]


def _with_loose(
    items: list[FlowItem], loose: list[FlowItem], regions: list[int]
) -> list[tuple[str, FlowItem]]:
    """Region items in flow order, each loose item behind the region it followed in the merge."""
    holder = {member: rank for rank, item in enumerate(items) for member in item.members}
    after: dict[int, list[FlowItem]] = {}
    for item in loose:
        index = item.members[0]
        before = [region for region in regions if region < index]
        after.setdefault(holder[before[-1]] if before else -1, []).append(item)
    ordered = [(item.kind, item) for item in after.get(-1, [])]
    for rank, item in enumerate(items):
        ordered.append((item.kind, item))
        ordered.extend((extra.kind, extra) for extra in after.get(rank, []))
    return ordered


def _page_block(block: dict[str, Any], finished: bool) -> PageBlock:
    region = block["region"]
    return PageBlock(
        key=block["block_id"],
        kind=block["kind"],
        text=block.get("text") or "",
        box=(region["x0"], region["y0"], region["x1"], region["y1"]),
        equation_number=_equation(block),
        finished=finished,
    )


def _equation(block: dict[str, Any]) -> str | None:
    number = block.get("equation_number")
    return str(number) if number else None


def _annotate(item: FlowItem, notes: list[dict[str, Any]]) -> None:
    lead = item.members[0]
    if item.moved:
        notes[lead]["flags"].append(_MOVED)
    for flag in item.flags:
        notes[lead]["flags"].append(_FLAG_TEXT.get(flag, flag))
