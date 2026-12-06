"""Identify changes to the fields an agent checks against the scan."""

from collections.abc import Iterator

from book_ocr.contracts.pilot_review import CheckField
from book_ocr.recovery.evaluation.metrics.reference.flow import (
    RefFlowBlock,
    RefFlowItem,
    RefFlowPage,
)

type FieldKey = tuple[str | None, CheckField]


def changed_fields(original: RefFlowPage, page: RefFlowPage) -> Iterator[FieldKey]:
    """Find field edits independently of the verdicts supplied for them."""
    if original.printed_page != page.printed_page:
        yield None, "printed_page"
    old_items = {item.item_id: item for item in original.items}
    old_blocks = {block.block_id: block for item in original.items for block in item.blocks}
    for item in page.items:
        previous = old_items.pop(item.item_id, None)
        if previous is None or _flow(previous) != _flow(item):
            yield item.item_id, "flow"
        for block in item.blocks:
            prior = old_blocks.get(block.block_id)
            fields = _new_fields(block) if prior is None else _block_edits(prior, block)
            yield from ((item.item_id, field) for field in fields)
    for item_id in old_items:
        yield item_id, "flow"


def unaccounted_order(original: RefFlowPage, page: RefFlowPage, corrected: set[FieldKey]) -> bool:
    """The relative order of items without a flow correction must still agree."""
    before = [item.item_id for item in original.items if (item.item_id, "flow") not in corrected]
    after = [item.item_id for item in page.items if (item.item_id, "flow") not in corrected]
    return before != after


def _flow(item: RefFlowItem) -> object:
    fragments = [(block.block_id, block.kind) for block in item.blocks]
    return item.kind, fragments


def _new_fields(block: RefFlowBlock) -> Iterator[CheckField]:
    match block.kind:
        case "figure":
            yield "figure_box"
            if block.caption_id is not None:
                yield "caption_link"
        case "formula":
            yield "latex"
        case "table":
            yield "table"
        case _:
            if block.text:
                yield "text"


def _block_edits(before: RefFlowBlock, after: RefFlowBlock) -> Iterator[CheckField]:
    if before.region != after.region:
        yield "figure_box" if after.kind == "figure" else "flow"
    match after.kind:
        case "figure":
            if before.caption_id != after.caption_id:
                yield "caption_link"
        case "formula":
            if (before.latex, before.equation_number) != (after.latex, after.equation_number):
                yield "latex"
        case "table":
            if before.table != after.table:
                yield "table"
        case _:
            if before.text != after.text:
                yield "text"
