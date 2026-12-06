"""The flow of one page's blocks, read on their own: the pilot pre-draft and the scorer both use it.

A pilot page is drafted, and a lane's page is scored, without its neighbours, so joins stop at the
page edge. The citation reader and the numbers each block prints come from the default reference
grammar, the same reading the vault uses.
"""

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from functools import cache

from book_ocr.recovery.document.flow.build import build_flow
from book_ocr.recovery.document.flow.items import base_items
from book_ocr.recovery.document.flow.types import Cites, FlowBlock, FlowItem, FlowRules, NumberKey

# A block's text and kind to the number it prints. Read from the render package on first use:
# the render package imports the metrics, which score through this module.
Numbers = Callable[[str, str, str | None], NumberKey | None]

_PAGE = 1


@dataclass(frozen=True, slots=True)
class PageBlock:
    """One block in the page's reading order, as either the draft or a lane holds it."""

    key: str
    kind: str
    text: str
    # x0, y0, x1, y1 on the rendered page.
    box: tuple[float, float, float, float]
    equation_number: str | None = None
    # A whole layout region: it joins the next block only across a hyphen or a turn.
    finished: bool = False


def page_flow(
    blocks: Sequence[PageBlock], width: float | None = None, *, turned: bool = False
) -> list[FlowItem]:
    """The ordered items of ``blocks``. ``width`` defaults to the widest block edge.

    A ``turned`` page was scanned upside down or sideways: as in the vault, its boxes are not in
    reading frame, so nothing on it joins or moves.
    """
    _numbers, cites = _grammar()
    flow = _flow_blocks(blocks, width)
    return build_flow(flow, FlowRules(cites, turned=frozenset({_PAGE}) if turned else frozenset()))


def lone_kind(block: PageBlock, context: Sequence[PageBlock], width: float | None = None) -> str:
    """The item kind ``block`` takes on its own, read beside the page's ``context`` blocks.

    The context supplies the figures, tables, and boxes a line may sit inside, so a label read
    within a figure is an aside and not a passage, and a caption line beside a table is a caption.
    """
    flow = _flow_blocks([*context, block], width)
    item = next(item for item in base_items(flow) if len(flow) - 1 in item.members)
    # Bound to a figure or table beside it, the line is that asset's caption.
    return "caption" if len(item.members) > 1 else item.kind


def _flow_blocks(blocks: Sequence[PageBlock], width: float | None) -> list[FlowBlock]:
    numbers, _cites = _grammar()
    page_width = width or max((block.box[2] for block in blocks), default=1.0)
    return [
        FlowBlock(
            key=block.key,
            pdf_page=_PAGE,
            role=block.kind,
            text=block.text,
            box=block.box,
            page_width=page_width,
            paragraph=block.finished,
            number=numbers(block.kind, block.text, block.equation_number),
        )
        for block in blocks
    ]


@cache
def _grammar() -> tuple[Numbers, Cites]:
    from book_ocr.recovery.publication.citations.catalog import canonical
    from book_ocr.recovery.publication.citations.grammar import load_grammar
    from book_ocr.recovery.publication.vault.text.flow_units import caption_number, citation_reader

    grammar = load_grammar(None)

    def numbers(kind: str, text: str, equation: str | None) -> NumberKey | None:
        if kind == "formula" and equation:
            return ("equation", canonical(equation))
        if kind in ("caption", "table"):
            return caption_number(text, grammar)
        return None

    return numbers, citation_reader(grammar)
