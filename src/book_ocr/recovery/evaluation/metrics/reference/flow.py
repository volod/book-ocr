"""Version 2 of a reference page: the page's content as the ordered items a reader meets.

A version 1 page lists blocks, each with its own reading order. A version 2 page lists items in
reading order: each names its kind and holds the fragments it joins, in order, each fragment a
block with its region, text, LaTeX or table, and caption link. Reading order is the item order and
then the fragment order, so a reviewer never renumbers blocks. Scoring flattens a version 2 page
into version 1 blocks for every metric that reads blocks and keeps the items for the flow metrics.
"""

from typing import Any, Final, Literal, Self, get_args

from pydantic import Field, model_validator

from book_ocr.contracts.base import StrictRow
from book_ocr.contracts.blocks import BlockKind
from book_ocr.recovery.evaluation.metrics.reference.parts import RefRegion, RefTable

REFERENCE_FLOW_VERSION: Final = 2
VERSION_KEY: Final = "reference_version"

# The item kinds the flow builder names, in ``book_ocr.recovery.document.flow.items``.
FlowItemKind = Literal[
    "passage",
    "heading",
    "list",
    "formula",
    "table",
    "figure",
    "caption",
    "footnote",
    "aside",
    "furniture",
    "marker",
]
FLOW_ITEM_KINDS: tuple[str, ...] = get_args(FlowItemKind)
# The items a split or a join is counted on: running text a reader follows across fragments.
PASSAGE_KINDS: Final = frozenset({"passage", "list"})
# An asset item holds exactly one block of its own kind, and its caption lines beside it.
_ASSETS: Final = frozenset({"formula", "table", "figure"})
_ASSET_BLOCKS: Final = frozenset({"formula", "table", "figure"})


class RefFlowBlock(StrictRow):
    """One fragment of an item. Its reading order is its place in the page's items."""

    block_id: str = Field(min_length=1)
    kind: BlockKind
    region: RefRegion
    text: str = ""
    latex: str | None = None
    table: RefTable | None = None
    caption_id: str | None = None
    equation_number: str | None = None


class RefFlowItem(StrictRow):
    """One item: a passage and its fragments, a heading, a formula, a table, a figure."""

    item_id: str = Field(min_length=1)
    kind: FlowItemKind
    blocks: list[RefFlowBlock] = Field(min_length=1)

    @model_validator(mode="after")
    def _blocks_fit_kind(self) -> Self:
        assets = [block for block in self.blocks if block.kind in _ASSET_BLOCKS]
        if self.kind in _ASSETS:
            if len(assets) != 1 or assets[0].kind != self.kind:
                raise ValueError(f"{self.item_id} {self.kind} item holds one {self.kind} block")
        elif assets:
            raise ValueError(f"{self.item_id} {self.kind} item holds a {assets[0].kind} block")
        return self


class RefFlowPage(StrictRow):
    """One PDF page of a version 2 reference."""

    reference_version: Literal[2]
    pdf_page: int = Field(ge=1)
    page_class: str = Field(min_length=1)
    printed_page: str | None = Field(min_length=1)
    width: int = Field(ge=1)
    height: int = Field(ge=1)
    items: list[RefFlowItem]

    @model_validator(mode="after")
    def _unique_items(self) -> Self:
        ids = [item.item_id for item in self.items]
        if len(ids) != len(set(ids)):
            raise ValueError("item ids repeat")
        return self

    def flattened(self) -> dict[str, Any]:
        """The version 1 page these items read as, with the items kept as flow spans."""
        blocks: list[dict[str, Any]] = []
        spans: list[dict[str, Any]] = []
        for item in self.items:
            for block in item.blocks:
                row = block.model_dump(mode="python")
                row["region"] = block.region
                row["table"] = block.table
                blocks.append({**row, "reading_order": len(blocks)})
            spans.append(
                {
                    "item_id": item.item_id,
                    "kind": item.kind,
                    "block_ids": [block.block_id for block in item.blocks],
                }
            )
        page = self.model_dump(mode="python", exclude={VERSION_KEY, "items"})
        return {**page, "blocks": blocks, "flow": spans}


def is_flow_page(data: object) -> bool:
    """Whether a decoded page file declares the version 2 format."""
    return isinstance(data, dict) and VERSION_KEY in data
