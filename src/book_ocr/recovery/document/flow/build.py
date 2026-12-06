"""Turn resolved blocks in reading order into the ordered items a reader meets.

The order is runs, then items, then passage joins across columns, pages, and
interruptions, then consecutive list entries as one list, then cited assets
after their first citation. Every input block lands in exactly one item, and
no text is rewritten: an item only names the blocks it is made of.
"""

from book_ocr.recovery.document.flow.items import base_items
from book_ocr.recovery.document.flow.joins import join_passages
from book_ocr.recovery.document.flow.place import place_assets
from book_ocr.recovery.document.flow.types import FlowBlock, FlowItem, FlowRules


def build_flow(blocks: list[FlowBlock], rules: FlowRules | None = None) -> list[FlowItem]:
    """The ordered flow of ``blocks``, which arrive in page reading order."""
    chosen = rules or FlowRules()
    items = base_items(blocks, chosen.turned)
    if chosen.joins:
        items = join_passages(blocks, items, chosen.turned)
    items = _lists(items)
    placed = place_assets(blocks, items, chosen.cites, chosen.turned)
    _check(blocks, placed)
    return placed


def _lists(items: list[FlowItem]) -> list[FlowItem]:
    grouped: list[FlowItem] = []
    for item in items:
        if grouped and item.kind == "list" and grouped[-1].kind == "list":
            last = grouped[-1]
            grouped[-1] = FlowItem(
                "list",
                last.runs + item.runs,
                (*last.joins, *item.joins),
                False,
                (*last.flags, *item.flags),
            )
        else:
            grouped.append(item)
    return grouped


def _check(blocks: list[FlowBlock], items: list[FlowItem]) -> None:
    seen = sorted(member for item in items for member in item.members)
    if seen != list(range(len(blocks))):
        raise ValueError("flow lost or repeated a block")
