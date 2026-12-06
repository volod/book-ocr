"""Flow order, wrongly split passages, and wrongly joined passages, counted apart.

A version 2 reference page holds its items. The lane's page is read into items by the same flow
builder the vault uses, on that page alone. Each hypothesis block goes to the reference block
that covers most of it -- an asset only to an asset of its own kind, text only to text -- when
that block covers at least half of it. A reference item then lands in the hypothesis items that
hold its blocks.

- Flow order is rank agreement over reference items, each ranked at the first hypothesis item it
  lands in. Two items one hypothesis item holds tie and are not compared, so a join is not also an
  order error, and a split keeps its first piece's place.
- A wrongly split passage is a reference passage or list that lands in more than one item.
- A wrongly joined passage is a hypothesis item that holds blocks of more than one reference
  passage or list.

A page the run's signals record as turned takes no join or move, as in the vault. A version 1
reference has no items and no flow metrics. A text-only lane cannot express them.
"""

from dataclasses import dataclass

from book_ocr.recovery.document.flow.page import PageBlock, page_flow
from book_ocr.recovery.evaluation.metrics.layout.geometry import Box, rank_agreement
from book_ocr.recovery.evaluation.metrics.reference.flow import PASSAGE_KINDS
from book_ocr.recovery.evaluation.metrics.reference.transcription import RefBlock, RefPage
from book_ocr.recovery.evaluation.metrics.report import MetricValue, absent, maybe
from book_ocr.recovery.evaluation.metrics.submission import HypBlock, PageSubmission
from book_ocr.recovery.evaluation.metrics.text.reading import reference_reading

# A hypothesis block belongs to the reference block that covers at least this share of its area.
COVER_SHARE = 0.5
_ASSETS = frozenset({"figure", "table", "formula"})


@dataclass(frozen=True)
class FlowCounts:
    """The flow metrics of one page. Counts are None where the flow was not measured."""

    order: MetricValue
    wrong_splits: int | None
    wrong_joins: int | None


def flow_counts(page: RefPage, submission: PageSubmission) -> FlowCounts | None:
    """None for a version 1 reference; absent counts for a lane that cannot express a flow."""
    if page.flow is None:
        return None
    if submission.text_only or not submission.present:
        return FlowCounts(absent(), None, None)
    landed = _landed(page, submission)
    passages = {i for i, span in enumerate(page.flow) if span.kind in PASSAGE_KINDS}
    splits = sum(1 for item in passages if len(landed.get(item, ())) > 1)
    held: dict[int, set[int]] = {}
    for item in passages:
        for rank in landed.get(item, ()):
            held.setdefault(rank, set()).add(item)
    joins = sum(1 for items_held in held.values() if len(items_held) > 1)
    ranks = [(item, min(found)) for item, found in sorted(landed.items())]
    return FlowCounts(maybe(rank_agreement(ranks)), splits, joins)


def _landed(page: RefPage, submission: PageSubmission) -> dict[int, set[int]]:
    """Each reference item's index to the ranks of the hypothesis items holding its blocks."""
    boxed = [block for block in submission.blocks if block.region is not None]
    hyps = sorted(boxed, key=lambda block: block.reading_order)
    blocks = [_page_block(block) for block in hyps]
    items = page_flow(blocks, float(page.width), turned=submission.turned)
    hyp_item = {member: rank for rank, item in enumerate(items) for member in item.members}
    owner = _owners(page)
    landed: dict[int, set[int]] = {}
    for index, block in enumerate(hyps):
        target = _cover(page.blocks, block)
        if target is not None:
            landed.setdefault(owner[target.block_id], set()).add(hyp_item[index])
    return landed


def _owners(page: RefPage) -> dict[str, int]:
    assert page.flow is not None
    return {block_id: index for index, span in enumerate(page.flow) for block_id in span.block_ids}


def _page_block(block: HypBlock) -> PageBlock:
    assert block.region is not None
    region = block.region
    return PageBlock(
        key=block.block_id,
        kind=block.kind,
        text=block.text,
        box=(region.x0, region.y0, region.x1, region.y1),
        equation_number=block.equation_number,
    )


def _cover(reference: list[RefBlock], block: HypBlock) -> RefBlock | None:
    assert block.region is not None
    box = block.region
    area = (box.x1 - box.x0) * (box.y1 - box.y0)
    if area <= 0:
        return None
    best: tuple[float, RefBlock] | None = None
    for candidate in reference:
        if not _compatible(candidate, block):
            continue
        share = _overlap(candidate, box) / area
        if share >= COVER_SHARE and (best is None or share > best[0]):
            best = (share, candidate)
    return best[1] if best is not None else None


def _compatible(reference: RefBlock, block: HypBlock) -> bool:
    if reference.kind in _ASSETS or block.kind in _ASSETS:
        return reference.kind == block.kind
    return bool(reference_reading(reference)) and bool(block.text.strip())


def _overlap(reference: RefBlock, box: Box) -> float:
    region = reference.region
    width = min(region.x1, box.x1) - max(region.x0, box.x0)
    height = min(region.y1, box.y1) - max(region.y0, box.y0)
    return max(0.0, width) * max(0.0, height)
