"""Build resolved render blocks and candidate pages for the field-reading tests."""

from book_ocr.contracts.blocks import Region
from book_ocr.contracts.resolve import ResolvedBlock, ResolvedSpan
from book_ocr.recovery.identity.fields.pages import FieldPage
from book_ocr.recovery.publication.vault.types import RenderBlock

WIDTH = 600
HEIGHT = 800


def block(
    pdf_page: int,
    text: str,
    kind: str = "body",
    ordinal: int = 0,
    box: tuple[float, float, float, float] = (40.0, 100.0, 560.0, 140.0),
) -> RenderBlock:
    """One resolved block with a box; a heading's box height stands for its type size."""
    block_id = f"p{pdf_page:04d}-b{ordinal:03d}"
    resolved = ResolvedBlock(
        block_id=block_id,
        anchor="a" * 64,
        engine="plant",
        variant="original",
        fallback=False,
        primary_text=text,
        text=text,
        spans=[ResolvedSpan(provenance="primary", text=text, start=0, end=len(text), adopted=True)],
    )
    return RenderBlock(
        pdf_page=pdf_page,
        page_id=f"p{pdf_page:04d}",
        ordinal=ordinal,
        reading_order=ordinal,
        kind=kind,
        role=kind,
        block_id=block_id,
        digest="d" * 64,
        text=text,
        region=Region(x0=box[0], y0=box[1], x1=box[2], y1=box[3], width=WIDTH, height=HEIGHT),
        resolved=resolved,
    )


def page(pdf_page: int, *texts: tuple[str, str, float], front: bool = True) -> FieldPage:
    """A candidate page from (kind, text, box height) triples, stacked down the page."""
    blocks: list[RenderBlock] = []
    top = 60.0
    for ordinal, (kind, text, height) in enumerate(texts):
        lines = text.count("\n") + 1
        box = (40.0, top, 560.0, top + height * lines)
        blocks.append(block(pdf_page, text, kind, ordinal, box))
        top = box[3] + 10.0
    return FieldPage(pdf_page, tuple(blocks), front)
