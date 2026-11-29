"""Order a page's pre-draft blocks by the flow builder the vault and the corpus read.

The reference format still holds one block per region, so a joined passage
stays as its fragments, now adjacent and in flow order, and each fragment's note
names the others. A cited table, figure, or formula follows its citing passage.
A join or a move the builder could not settle is a note for the reviewer.
"""

from typing import Any

from book_ocr.flow.build import build_flow
from book_ocr.flow.constants import JOIN_UNCLEAR, PLACEMENT_UNCLEAR
from book_ocr.flow.types import FlowBlock, FlowItem, FlowRules, NumberKey
from book_ocr.render.catalog import canonical
from book_ocr.render.flow_units import caption_number, citation_reader
from book_ocr.render.grammar import ReferenceGrammar, load_grammar

_JOINED = "One passage with {others}."
_MOVED = "Moved after the passage that cites it."
_FLAG_TEXT = {
    JOIN_UNCLEAR: "Check whether the next passage continues this one.",
    PLACEMENT_UNCLEAR: "Check where this item belongs: another item shares its number.",
}


def flow_order(
    blocks: list[dict[str, Any]],
    notes: list[dict[str, Any]],
    finished: list[bool],
    width: float | None,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Blocks and their aligned notes in flow order, with reading order renumbered.

    ``finished`` marks a block drafted from a whole layout region: like a ledger
    region, it joins the next block only across a hyphen or a column, page, or
    interruption.
    """
    grammar = load_grammar(None)
    cites = citation_reader(grammar)
    page_width = width or max((float(block["region"]["x1"]) for block in blocks), default=1.0)
    flow = [
        _flow_block(block, page_width, grammar, done)
        for block, done in zip(blocks, finished, strict=True)
    ]
    items = build_flow(flow, FlowRules(cites))
    for item in items:
        _annotate(item, blocks, notes)
    order = [index for item in items for index in item.members]
    ordered = [blocks[index] for index in order]
    for position, block in enumerate(ordered):
        block["reading_order"] = position
    return ordered, [notes[index] for index in order]


def _flow_block(
    block: dict[str, Any], width: float, grammar: ReferenceGrammar, finished: bool
) -> FlowBlock:
    region = block["region"]
    return FlowBlock(
        key=block["block_id"],
        pdf_page=1,
        role=block["kind"],
        text=block.get("text") or "",
        box=(region["x0"], region["y0"], region["x1"], region["y1"]),
        page_width=width,
        paragraph=finished,
        number=_number(block, grammar),
    )


def _number(block: dict[str, Any], grammar: ReferenceGrammar) -> NumberKey | None:
    if block["kind"] == "formula" and block.get("equation_number"):
        return ("equation", canonical(str(block["equation_number"])))
    if block["kind"] in ("caption", "table"):
        return caption_number(block.get("text") or "", grammar)
    return None


def _annotate(item: FlowItem, blocks: list[dict[str, Any]], notes: list[dict[str, Any]]) -> None:
    members = item.members
    if item.joins:
        for index in members:
            others = ", ".join(blocks[other]["block_id"] for other in members if other != index)
            notes[index]["flags"].append(_JOINED.format(others=others))
    lead = members[0]
    if item.moved:
        notes[lead]["flags"].append(_MOVED)
    for flag in item.flags:
        notes[lead]["flags"].append(_FLAG_TEXT.get(flag, flag))
