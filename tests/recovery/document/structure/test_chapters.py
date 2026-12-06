"""Chapter openings recognition reads as one block, their outlines, table rows, and node ids."""

from tests.recovery.document.structure.test_structure import _flat, _Pages, _walk

_PROSE = "Ordinary prose that runs across the page."


def _folio(book: _Pages, pdf: int, printed: str) -> None:
    book.add(pdf, printed, 900, 40, kind="page-number", w=40, h=20)


def _three_chapters() -> _Pages:
    """Chapter 2 opens in one block with its byline; its outline lists 2.1 and 2.2 in blocks
    spread down the page, and a table in it numbers rows like chapter 1's sections. The
    contents lost chapter 3's own line and keeps its section."""
    book = _Pages()
    book.add(1, "Table of Contents", 80, 70, w=300)
    for index, entry in enumerate(
        (
            "1 Orbits ...... 1",
            "1.1 Kepler ...... 1",
            "1.2 Drag ...... 3",
            "2 Payloads ...... 4",
            "2.1 Optics ...... 4",
            "2.2 Radio ...... 6",
            "3.1 Budget ...... 7",
        )
    ):
        book.add(1, entry, 80, 160 + index * 40, w=420)
    for pdf in range(2, 9):
        _folio(book, pdf, str(pdf - 1))
    book.add(2, "1 Orbits", 80, 180, w=280)
    book.add(2, "1.1 Kepler", 80, 300, w=280)
    book.add(2, _PROSE, 80, 360, w=700)
    book.add(3, _PROSE, 80, 200, w=700)
    book.add(4, "1.2 Drag", 80, 180, w=280)
    book.add(4, _PROSE, 80, 260, w=700)
    opening = "2 Payloads\nAnn Author, Example Labs\nThis chapter covers optics and radio."
    book.add(5, "", 200, 150, w=500, h=90, raw=opening)
    book.add(5, "", 200, 260, w=400, h=50, raw="2.1 Optics\nLenses; Mirrors")
    book.add(5, "", 200, 360, w=400, h=50, raw="2.2 Radio\nAntennas; Links")
    book.add(5, "2.1 Optics", 80, 500, w=280)
    book.add(5, _PROSE, 80, 560, w=700)
    book.add(6, "1.1 Ground Segment Costs", 120, 300, w=300)
    book.add(6, "1.2 Launch Segment Costs", 120, 400, w=300)
    book.add(6, _PROSE, 80, 600, w=700)
    book.add(7, "2.2 Radio", 80, 180, w=280)
    book.add(7, _PROSE, 80, 260, w=700)
    implied = "3 Budgets\nBea Writer, Example Labs\n3.1 Budget\nRules; Margins; Allocation"
    book.add(8, "", 200, 150, w=500, h=90, raw=implied)
    book.add(8, "3.1 Budget", 80, 400, w=280)
    book.add(8, _PROSE, 80, 460, w=700)
    return book


def test_a_contents_chapter_is_anchored_at_its_printed_page_and_outlines_are_not_headings():
    structure = _three_chapters().infer()
    assert _walk(structure.hierarchy)[1:] == [
        ("chapter", "1", "Orbits", 2, 4),
        ("section", "1.1", "Kepler", 2, 3),
        ("section", "1.2", "Drag", 4, 4),
        ("chapter", "2", "Payloads", 5, 7),
        ("section", "2.1", "Optics", 5, 6),
        ("section", "2.2", "Radio", 7, 7),
        ("chapter", "3", "Budgets", 8, 8),
        ("section", "3.1", "Budget", 8, 8),
    ]
    chapter = next(node for node in _flat(structure.hierarchy) if node.number == "2")
    assert chapter.block_id == "p0005-b0001"
    assert "contents" in chapter.evidence and "numbered-heading" in chapter.evidence
    assert not [item for item in structure.conflicts if item.kind == "contents-without-heading"]


def test_a_section_the_contents_places_is_found_where_its_line_opens_a_block():
    book = _Pages()
    book.add(1, "Table of Contents", 80, 70, w=300)
    book.add(1, "1 Orbits ...... 1", 80, 160, w=420)
    book.add(1, "1.1 Defining the Long Mission Concepts (Step 6)—How Pieces Fit ...... 2", 80, 200)
    for pdf in (2, 3):
        _folio(book, pdf, str(pdf - 1))
    book.add(2, "1 Orbits", 80, 180, w=280)
    book.add(2, _PROSE, 80, 260, w=700)
    long_heading = "1.1 Defining the Long Mission Concepts\nSo far we have seen how the parts fit."
    book.add(3, "", 80, 500, w=700, h=60, raw=long_heading)
    structure = book.infer()
    section = next(node for node in _flat(structure.hierarchy) if node.number == "1.1")
    assert (section.pdf_start, section.title) == (
        3,
        "Defining the Long Mission Concepts (Step 6)—How Pieces Fit",
    )


def test_numbered_table_rows_of_an_earlier_chapter_are_not_headings_but_a_repeat_is():
    book = _three_chapters()
    book.add(9, "1.1 Kepler", 80, 180, w=280)
    book.add(9, "1.1.1 Ellipses", 80, 260, w=280)
    book.add(9, _PROSE, 80, 330, w=700)
    numbers = [node.number for node in _flat(book.infer().hierarchy)]
    assert numbers.count("1.1") == 2
    assert numbers.count("1.2") == 1
    assert "1.1.1" in numbers


def test_appendices_in_the_contents_are_lettered_entries_anchored_on_their_pages():
    book = _Pages()
    book.add(1, "Table of Contents", 80, 70, w=300)
    book.add(1, "1 Orbits ...... 1", 80, 160, w=420)
    book.add(1, "Appendices", 80, 200, w=200)
    book.add(1, "A Mass Budget ...... 2", 80, 240, w=420)
    book.add(1, "B Orbit Data ...... 3", 80, 280, w=420)
    for pdf in (2, 3, 4):
        _folio(book, pdf, str(pdf - 1))
    book.add(2, "1 Orbits", 80, 180, w=280)
    book.add(2, _PROSE, 80, 260, w=700)
    book.add(3, "", 200, 150, w=500, h=90, raw="Appendix A\nMass Budget\nAnn Author, Example Labs")
    book.add(3, _PROSE, 80, 300, w=700)
    long_title = "Appendix B Orbit Data and Other Constants of the Sun, Earth, and Moon"
    book.add(4, long_title, 200, 150, w=600, h=60)
    book.add(4, _PROSE, 80, 300, w=700)
    structure = book.infer()
    chapters = [
        (node.number, node.title, node.pdf_start)
        for node in structure.hierarchy.children
        if node.level == "chapter"
    ]
    assert chapters == [("1", "Orbits", 2), ("A", "Mass Budget", 3), ("B", "Orbit Data", 4)]
    assert not [item for item in structure.conflicts if item.kind == "contents-without-heading"]


def test_every_node_id_is_unique_and_a_numbered_chapter_keeps_its_own():
    book = _Pages()
    for pdf, text in ((1, "1 Alpha"), (2, "References"), (3, "2 Beta"), (4, "References")):
        book.add(pdf, text, 80, 160, w=280)
        book.add(pdf, _PROSE, 80, 300, w=700)
    book.add(5, "1 Alpha", 80, 160, w=280)
    book.add(5, "1.1 Start", 80, 240, w=280)
    book.add(5, _PROSE, 80, 300, w=700)
    structure = book.infer()
    ids = [node.node_id for node in _flat(structure.hierarchy)]
    assert len(ids) == len(set(ids))
    assert [node.node_id for node in structure.hierarchy.children] == [
        "book/chapter-1",
        "book/chapter-references",
        "book/chapter-2",
        "book/chapter-references-2",
        "book/chapter-1-2",
    ]
    assert structure.hierarchy.children[-1].children[0].node_id == "book/chapter-1-2/section-1-1"
