"""Block ids land where Obsidian files them: each on a section of its own, a page anchor at its page.

`filed` applies the rule measured in Obsidian 1.15.1 (record 0065): an id on a line of its own
names the Markdown section directly above it, and a later id on that section replaces it.
"""

import re
from pathlib import Path

from book_ocr.recovery.publication.validate.block_ids import block_id_findings
from book_ocr.recovery.publication.validate.types import VaultDoc
from book_ocr.recovery.publication.vault.block_ids import ANCHOR_CARRIER
from book_ocr.recovery.publication.vault.text.prose import render_units
from book_ocr.recovery.publication.vault.types import RenderBlock, RenderContext, Unit

_ID = re.compile(r"^\^([A-Za-z][A-Za-z0-9-]*)$")


def _block(pdf: int, ordinal: int, role: str, text: str) -> RenderBlock:
    return RenderBlock(
        pdf_page=pdf,
        page_id=f"p{pdf:04d}",
        ordinal=ordinal,
        reading_order=ordinal,
        kind="figure" if role == "figure" else "text",
        role=role,
        block_id=f"p{pdf:04d}-b{ordinal:04d}",
        digest="",
        text=text,
        region=None,
        resolved=None,
    )


def _unit(block: RenderBlock) -> Unit:
    return Unit(block.role, (block,), block.text, False)


def _ctx(anchors: dict[str, str], suppressed: frozenset[str] = frozenset()) -> RenderContext:
    return RenderContext(
        book="book",
        fallback=False,
        anchors=anchors,
        equations={},
        assets={"p0002-b0001": "assets/ch01/figure_1-1.png"},
        levels={"p0003-b0000": 2},
        content_href=lambda pdf: f"../source/book.pdf#page={pdf}",
        toc_href=str,
        suppressed=suppressed,
    )


def filed(markdown: str) -> dict[str, str]:
    """Each id Obsidian keeps, and the first line of the section it files the id under."""
    sections: list[str] = []
    owner: dict[int, str] = {}
    for chunk in re.split(r"\n\s*\n", markdown.strip()):
        matched = _ID.match(chunk.strip())
        if matched is None:
            sections.append(chunk.splitlines()[0])
        elif sections:
            owner[len(sections) - 1] = matched.group(1)
    return {name: sections[index] for index, name in owner.items()}


def _book() -> tuple[list[Unit], RenderContext]:
    """Page 1 ends with a figure-free paragraph; page 2 opens with a figure that ends the page;
    page 3 opens with a numbered heading; page 4 holds only a suppressed item."""
    blocks = [
        _block(1, 0, "running-header", "Orbits"),
        _block(1, 1, "paragraph", "The last words of page one."),
        _block(2, 1, "figure", "Fig. 1-1. A transfer."),
        _block(3, 0, "heading", "1.2 Transfers"),
        _block(3, 1, "paragraph", "Text of the section."),
        _block(4, 0, "figure", "Fig. 1-2. A suppressed drawing."),
        _block(5, 0, "paragraph", "Page five."),
        _block(3, 2, "paragraph", "A second block of the same paragraph."),
    ]
    anchors = {
        "p0002-b0001": "fig-1-1",
        "p0003-b0000": "sec-1-2",
        "p0003-b0001": "eq-1-1",
        "p0004-b0000": "fig-1-2",
        "p0003-b0002": "tbl-1-1",
    }
    two_names = Unit("paragraph", (blocks[4], blocks[7]), blocks[4].text, False)
    units = [_unit(b) for b in blocks[:4]] + [two_names] + [_unit(b) for b in blocks[5:7]]
    return units, _ctx(anchors, frozenset({"p0004-b0000"}))


def _pages() -> dict[int, str]:
    return {pdf: f"p{pdf:04d}" for pdf in range(1, 6)}


def test_a_page_anchor_names_a_carrier_just_before_its_page() -> None:
    units, ctx = _book()
    markdown = render_units(units, ctx, _pages())
    ids = filed(markdown)
    for page in ("p0001", "p0002", "p0003", "p0004", "p0005"):
        assert ids[page] == ANCHOR_CARRIER, page
    lines = [line for line in markdown.splitlines() if line.strip()]
    after = lines[lines.index("^p0003") + 1]
    assert after == "## 1.2 Transfers"
    assert "The last words of page one." not in ids.values()


def test_every_item_id_is_filed_on_its_own_item() -> None:
    units, ctx = _book()
    ids = filed(render_units(units, ctx, _pages()))
    assert ids["fig-1-1"].startswith("[")  # the figure's page link closes the figure
    assert ids["sec-1-2"] == "## 1.2 Transfers"
    assert set(ids) >= {"fig-1-1", "sec-1-2", "eq-1-1", "tbl-1-1", "fig-1-2"}


def test_a_second_id_on_one_item_and_an_unrendered_item_take_carriers() -> None:
    units, ctx = _book()
    ids = filed(render_units(units, ctx, _pages()))
    assert ids["eq-1-1"] == "Text of the section."
    assert ids["tbl-1-1"] == ANCHOR_CARRIER
    assert ids["fig-1-2"] == ANCHOR_CARRIER


def _doc(body: str) -> VaultDoc:
    return VaultDoc("content/note.md", Path("content/note.md"), {}, body, None)


def test_validation_flags_ids_obsidian_would_lose_or_misfile() -> None:
    old = "^p0001\n\nText.\n\n![[fig.png]]\n\n^fig-1-1\n\n^p0002\n\nMore.\n"
    details = [finding.detail for finding in block_id_findings([_doc(old)])]
    assert "block anchor ^p0001 has no block above it" in details
    assert "block anchor ^fig-1-1 is replaced by ^p0002 on the same block" in details
    assert "page anchor ^p0002 names the block before its page, not a carrier" in details
    assert len(details) == 3


def test_validation_accepts_carriers_and_one_id_per_block() -> None:
    units, ctx = _book()
    body = render_units(units, ctx, _pages())
    assert block_id_findings([_doc(body)]) == []
