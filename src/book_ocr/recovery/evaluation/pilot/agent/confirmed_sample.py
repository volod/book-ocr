"""A seeded sample of the agent's confirmed field verdicts, for an independent re-check.

The reviewer, or a second model the owner designates, re-reads each sampled field against its
scan crop without the first check's reasoning. Disagreements over the sample measure the agent
check's error, which is the reference's noise floor. The draw depends only on the seed and on
the latest agent checks, so another checker draws the same items.
"""

import random
from collections.abc import Callable
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

from book_ocr.recovery.evaluation.pilot.agent.check import latest_check

if TYPE_CHECKING:
    from book_ocr.recovery.evaluation.pilot.session import Review

CONFIRMED = "confirmed"


@dataclass(frozen=True)
class SampledField:
    """One confirmed verdict: where it is, and what the checked draft says there."""

    page_id: str
    pdf_page: int
    page_class: str
    item_id: str | None
    field: str
    kind: str
    regions: list[dict[str, float]]
    value: Any


def confirmed_sample(review: "Review", size: int, seed: int) -> list[SampledField]:
    """`size` confirmed field verdicts drawn without replacement, in page and item order."""
    pool = [row for entry in review.manifest.pages for row in _confirmed(review, entry.id)]
    pool.sort(key=lambda row: (row.pdf_page, row.item_id or "", row.field))
    if size >= len(pool):
        return pool
    chosen = sorted(random.Random(seed).sample(range(len(pool)), size))
    return [pool[index] for index in chosen]


def _confirmed(review: "Review", page_id: str) -> list[SampledField]:
    found = latest_check(review.root, page_id)
    if found is None:
        return []
    check = found[1]
    entry = review.pages[page_id]
    items = {str(item["item_id"]): item for item in check.page.get("items", [])}
    rows: list[SampledField] = []
    for verdict in check.verdicts:
        if verdict.verdict != CONFIRMED:
            continue
        item = items.get(verdict.item_id or "")
        rows.append(
            SampledField(
                page_id=page_id,
                pdf_page=entry.number,
                page_class=entry.page_class,
                item_id=verdict.item_id,
                field=verdict.field,
                kind=str(item.get("kind")) if item else "page",
                regions=[dict(block["region"]) for block in item["blocks"]] if item else [],
                value=_value(verdict.field, item, check.page),
            )
        )
    return rows


_FIELD_VALUES: dict[str, Callable[[list[dict[str, Any]]], list[Any]]] = {
    "text": lambda blocks: [block.get("text", "") for block in blocks],
    "latex": lambda blocks: [block.get("latex") for block in blocks if block.get("latex")],
    "table": lambda blocks: [block.get("table") for block in blocks if block.get("table")],
    "caption_link": lambda blocks: [
        block.get("caption_id") for block in blocks if block.get("kind") == "figure"
    ],
    "figure_box": lambda blocks: [
        block["region"] for block in blocks if block.get("kind") == "figure"
    ],
}


def _value(field: str, item: dict[str, Any] | None, page: dict[str, Any]) -> Any:
    """What the checked draft says for the field: the folio, or the item's field values."""
    if item is None:
        return page.get("printed_page")
    blocks = list(item.get("blocks", []))
    extract = _FIELD_VALUES.get(field)
    if extract is None:
        return [block.get("block_id") for block in blocks]
    return extract(blocks)
