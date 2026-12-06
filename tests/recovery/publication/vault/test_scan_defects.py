"""Scan and book defects: found from the run's own evidence and told to the reader in words."""

from pathlib import Path

from book_ocr.contracts.scan_condition import ScanDefect
from book_ocr.contracts.structure import DocumentStructure, StructureConflict, StructureNode
from book_ocr.recovery.document.structure.folios.page_labels import page_labels
from book_ocr.recovery.publication.vault.defects.notes import note_callout, summary_lines
from book_ocr.recovery.publication.vault.defects.scan_defects import scan_defects
from book_ocr.recovery.publication.vault.defects.types import defect
from book_ocr.recovery.publication.vault.file_names import VaultNames
from book_ocr.recovery.publication.vault.notes.page_index import render_page_index
from book_ocr.recovery.publication.vault.types import BookLoad, PageScan, RenderBlock, RenderContext
from tests.recovery.document.structure.test_page_labels import _page

_WORDS = " ".join(f"word{index}" for index in range(60))
_OTHER = " ".join(f"other{index}" for index in range(60))


def _text(pdf: int, text: str, role: str = "body") -> RenderBlock:
    return RenderBlock(
        pdf_page=pdf,
        page_id=f"p{pdf:04d}",
        ordinal=0,
        reading_order=0,
        kind="text",
        role=role,
        block_id=f"p{pdf:04d}-b0000",
        digest="",
        text=text,
        region=None,
        resolved=None,
    )


def _load(
    printed: list[str | None],
    texts: dict[int, str],
    conflicts: list[StructureConflict] | None = None,
    scans: dict[int, PageScan] | None = None,
    blank: tuple[int, ...] = (),
    turned: frozenset[int] = frozenset(),
    headings: list[tuple[str, int]] | None = None,
) -> BookLoad:
    pages = [
        _page(pdf, value, "arabic" if value else "none", "observed" if value else "unnumbered")
        for pdf, value in enumerate(printed, start=1)
    ]
    children = [_node(number, pdf) for number, pdf in headings or []]
    structure = DocumentStructure.model_construct(
        pages=pages, conflicts=conflicts or [], hierarchy=_node("", 1, children)
    )
    blocks = [_text(pdf, text) for pdf, text in texts.items()]
    blocks.extend(_text(pdf, "", "blank") for pdf in blank)
    return BookLoad(
        config=None,  # type: ignore[arg-type]
        structure=structure,
        pdf=Path("book.pdf"),
        blocks=blocks,
        images={},
        turned=turned,
        scans=scans or {},
    )


def _node(number: str, pdf: int, children: list[StructureNode] | None = None) -> StructureNode:
    return StructureNode.model_construct(
        node_id=f"n-{number or 'book'}",
        level="section" if number else "book",
        number=number,
        title=f"Title {number}" if number else "",
        pdf_start=pdf,
        pdf_end=pdf,
        children=children or [],
    )


def _kinds(defects: list[ScanDefect]) -> list[tuple[str, int, int | None, str]]:
    return [
        (item.kind, item.pdf_page, item.other_pdf_page, item.printed_span()) for item in defects
    ]


def test_a_repeated_run_is_a_duplicate_of_its_first_copy_not_a_numbering_break() -> None:
    # PDF 4-5 repeat PDF 2-3, folios and all; the folios jump back, but that is the repeat.
    loaded = _load(
        ["1", "2", "3", "2", "3", "4"],
        {1: _OTHER, 2: _WORDS, 3: _WORDS[::-1], 4: _WORDS, 5: _WORDS[::-1], 6: "short"},
    )
    assert _kinds(scan_defects(loaded)) == [("duplicate", 4, 2, ""), ("duplicate", 5, 3, "")]


def test_a_folio_gap_names_the_missing_pages_and_a_contents_chapter_inside_them() -> None:
    conflicts = [
        StructureConflict(
            kind="contents-without-heading",
            number="7",
            contents_title="Propulsion",
            printed="12",
            pdf_page=1,
            detail="contents entry has no matching heading",
        ),
        StructureConflict(
            kind="contents-without-heading",
            number="8",
            contents_title="Power",
            printed="21",
            pdf_page=1,
            detail="contents entry has no matching heading",
        ),
    ]
    loaded = _load(["9", "10", "20", "21", "20", "22", "22"], {}, conflicts)
    assert _kinds(scan_defects(loaded)) == [
        ("missing-pages", 3, 2, "11-19"),
        ("missing-chapter", 3, 2, "12"),
        ("unrecognized-chapter", 4, None, "21"),
        ("out-of-order", 5, 4, ""),
        ("repeated-folio", 7, 6, ""),
    ]


def test_blank_dark_partial_and_turned_pages_are_each_marked() -> None:
    scans = {
        1: PageScan(1000, 1400, 0.1),
        2: PageScan(1000, 1400, 0.95),
        3: PageScan(500, 700, 0.1),
        4: PageScan(1000, 1400, 0.1),
    }
    loaded = _load(["1", "2", "3", "4"], {}, scans=scans, blank=(4,), turned=frozenset({1}))
    assert [(item.kind, item.pdf_page) for item in scan_defects(loaded)] == [
        ("turned", 1),
        ("dark", 2),
        ("partial", 3),
        ("blank", 4),
    ]


def test_the_reader_is_told_what_is_wrong_where_and_which_copy_to_read() -> None:
    labels = page_labels(
        DocumentStructure.model_construct(
            pages=[_page(pdf, str(pdf + 10), "arabic", "observed") for pdf in range(1, 9)]
        )
    )
    defects = (
        defect("duplicate", 5, 2),
        defect("duplicate", 6, 3),
        defect("missing-pages", 8, 7, (18, 30)),
        defect("blank", 1),
    )

    def link(pdf: int) -> str:
        return f"[{labels.page(pdf)}](note.md#^p{pdf:04d})"

    copy = note_callout({5, 6}, defects, labels, link)
    assert copy.startswith("> [!warning] Scan defects on these pages")
    assert "pp. 15-16 (PDF 5-6) repeat pp. 12-13 (PDF 2-3): the scan holds these pages" in copy
    assert "[p. 12 (PDF 2)](note.md#^p0002)" in copy
    first = note_callout({2, 3}, defects, labels, link)
    assert "pp. 12-13 (PDF 2-3) appear again at pp. 15-16 (PDF 5-6): this is the first" in first
    before = note_callout({7}, defects, labels, link)
    assert "printed pp. 18-30 are not in the scan. The book continues at [p. 18" in before
    assert note_callout({1}, defects, labels, link).startswith("> [!info] Scan notes")
    assert note_callout({4}, defects, labels, link) == ""
    assert summary_lines(defects, labels, link)[-1] == "Blank pages: p. 11 (PDF 1)."


def _contents(number: str, printed: str) -> StructureConflict:
    return StructureConflict(
        kind="contents-without-heading",
        number=number,
        contents_title="Somewhere",
        printed=printed,
        pdf_page=1,
        detail="contents entry has no matching heading",
    )


def test_a_folio_jump_the_text_runs_across_is_skipped_numbers_not_missing_pages() -> None:
    texts = {2: "the attitude of the space-", 3: "craft is held by wheels."}
    assert _kinds(scan_defects(_load(["9", "10", "20"], texts))) == [
        ("skipped-numbers", 3, 2, "11-19")
    ]
    # A sentence that runs on in lowercase joins too.
    texts = {2: "the attitude of the", 3: "spacecraft is held."}
    assert _kinds(scan_defects(_load(["9", "10", "20"], texts)))[0][0] == "skipped-numbers"


def test_a_folio_jump_stays_missing_pages_without_proof_that_nothing_is_lost() -> None:
    ends = {2: "the chapter ends here.", 3: "the next one starts."}
    joins = {2: "the attitude of the space-", 3: "craft is held by wheels."}
    # The text does not run on: a sentence ends at the jump.
    assert _kinds(scan_defects(_load(["9", "10", "20"], ends)))[0][0] == "missing-pages"
    # The contents lists a section inside the jump.
    listed = _load(["9", "10", "20"], joins, [_contents("3.2", "14")])
    assert _kinds(scan_defects(listed))[0][0] == "missing-pages"
    # An unnumbered page of the scan lies between the two sides.
    between = _load(["9", "10", None, "20"], {2: joins[2], 4: joins[3]})
    assert _kinds(scan_defects(between))[0][0] == "missing-pages"


def test_a_heading_outside_the_book_section_order_is_marked_and_the_rest_are_not() -> None:
    # A chapter-3 opening outline lists 3.3 before 3.1, and a stray 7.1 sits inside 3.2.
    headings = [("3", 1), ("3.3", 1), ("3.1", 2), ("3.2", 3), ("7.1", 4), ("3.3", 5), ("4", 6)]
    loaded = _load(["1", "2", "3", "4", "5", "6"], {}, headings=headings)
    found = [item for item in scan_defects(loaded) if item.kind == "heading-order"]
    assert [
        (item.pdf_page, item.title, (item.section_before, item.section_after)) for item in found
    ] == [
        (1, "3.3 Title 3.3", ("3", "3.1")),
        (4, "7.1 Title 7.1", ("3.2", "3.3")),
    ]
    labels = page_labels(loaded.structure)
    text = note_callout({4}, scan_defects(loaded), labels, labels.page)
    assert "Heading 7.1 Title 7.1 on p. 4 (PDF 4) is out of the book's section order: in the" in (
        text
    )
    assert "comes after 3.2 and before 3.3" in text
    two = tuple(
        defect("heading-order", 4, title=title, between=("3.2", "3.3"))
        for title in ("7.1 Space", "7.2 Ground")
    )
    grouped = note_callout({4}, two, labels, labels.page)
    assert "Headings 7.1 Space; 7.2 Ground on p. 4 (PDF 4) are out of the book's section" in grouped
    assert "in the scan they come after 3.2 and before 3.3" in grouped
    summary = summary_lines(scan_defects(loaded), labels, labels.page)
    assert summary[-1].endswith(": 3.3 on p. 1 (PDF 1), 7.1 on p. 4 (PDF 4).")


def test_a_one_page_gap_reads_as_one_page_and_pages_lists_each_gaps_own_chapters() -> None:
    labels = page_labels(
        DocumentStructure.model_construct(
            pages=[_page(pdf, str(pdf + 10), "arabic", "observed") for pdf in range(1, 9)]
        )
    )
    one = (defect("missing-pages", 4, 3, (14, 14)),)
    assert "Printed p. 14 is not in the scan. They belong" in note_callout(
        {4}, one, labels, labels.page
    )
    assert "printed p. 14 is not in the scan. The book continues" in note_callout(
        {3}, one, labels, labels.page
    )
    # Two gaps end on one page; each Pages row lists only the chapter inside it.
    two = (
        defect("missing-pages", 4, 3, (14, 16)),
        defect("missing-pages", 4, 3, (18, 20)),
        defect("missing-chapter", 4, 3, (15, 15), title="5 Power"),
        defect("missing-chapter", 4, 3, (19, 19), title="6 Heat"),
    )
    ctx = RenderContext(
        book="book",
        fallback=False,
        anchors={},
        equations={},
        assets={},
        levels={},
        content_href=str,
        toc_href=str,
        names=VaultNames(labels=labels),
        defects=two,
    )
    rows = render_page_index({}, ctx, [(4, "p0004")]).splitlines()
    assert "| pp. 14-16 | - | not in the scan; holds chapter 5 Power | - | missing |" in rows
    assert "| pp. 18-20 | - | not in the scan; holds chapter 6 Heat | - | missing |" in rows
