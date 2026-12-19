"""Printed pages on a scan that sits lower on the image, skips pages, or repeats a run of them.

Synthetic lines only: the target scan's repeated chapter and missing chapter are planted here as
plain numerals, never as page content.
"""

from tests.recovery.document.structure.test_structure import _flat, _mapping, _Pages

_PROSE = "Ordinary prose on this page."


def _page(book: _Pages, pdf: int, folio: str | None, top: float = 40, header: str = "") -> None:
    if folio is not None:
        book.add(pdf, folio, 900, top, w=40, h=20)
    if header:
        book.add(pdf, header, 380, top, w=240, h=20)
    book.add(pdf, _PROSE, 80, top + 140, w=600)


def test_a_scan_that_repeats_and_skips_printed_pages_keeps_every_series():
    book = _Pages()
    for pdf in range(1, 11):
        _page(book, pdf, str(pdf + 10))  # printed 11-20
    for pdf in range(11, 16):
        _page(book, pdf, str(pdf + 5))  # the scan repeats printed 16-20
    for pdf in range(16, 26):
        _page(book, pdf, str(pdf + 15))  # printed 21-30 are missing: 31-40
    structure = book.infer()
    assert _mapping(structure) == [
        (pdf, str(value), "observed")
        for pdf, value in [(p, p + 10) for p in range(1, 11)]
        + [(p, p + 5) for p in range(11, 16)]
        + [(p, p + 15) for p in range(16, 26)]
    ]
    breaks = [conflict for conflict in structure.conflicts if conflict.kind == "folio-break"]
    assert [(item.pdf_page, item.printed) for item in breaks] == [(11, "16"), (16, "31")]
    assert "repeats" in breaks[0].detail
    assert "lacks 10 printed pages" in breaks[1].detail
    assert structure.ambiguous_folios == ["16", "17", "18", "19", "20"]


def test_one_stray_numeral_never_opens_a_break():
    book = _Pages()
    for pdf in range(1, 13):
        _page(book, pdf, "608" if pdf == 6 else str(pdf + 10))
    structure = book.infer()
    assert structure.pages[5].printed == "16"
    assert (structure.pages[5].status, structure.pages[5].fallback) == ("gap", True)
    assert not [conflict for conflict in structure.conflicts if conflict.kind == "folio-break"]


def test_a_folio_lower_on_the_scan_is_read_and_a_section_number_beside_it_claims_nothing():
    book = _Pages()
    for pdf in range(1, 9):
        top = 40 if pdf % 2 else 200  # every other page sits 0.11 lower on the image
        _page(book, pdf, str(pdf + 100), top=top, header="Orbit Design")
    book.add(4, "3", 60, 210, w=30, h=20)  # a section number read without its point
    book.add(7, "106", 60, 50, w=30, h=20)  # the same, and equal to another page's folio
    structure = book.infer()
    assert [page.printed for page in structure.pages] == [str(pdf + 100) for pdf in range(1, 9)]
    assert all(page.status == "observed" for page in structure.pages)
    assert structure.ambiguous_folios == []
    assert {header.text for header in structure.headers} == {"Orbit Design"}


def test_an_index_name_atop_every_page_opens_one_section():
    book = _Pages()
    _page(book, 1, "1")
    book.add(1, "1 Orbits", 80, 200, w=300)
    for pdf in range(2, 6):
        # The scan sits lower on the image: the page's top line is below the fixed header band.
        book.add(pdf, str(pdf), 900, 125, w=40, h=20)
        book.add(pdf, "Index", 450, 130 if pdf > 2 else 260, w=80, h=20)
        book.add(pdf, "Apogee ....12", 80, 360, w=300)
    structure = book.infer()
    chapters = [
        (node.title, node.pdf_start, node.pdf_end)
        for node in _flat(structure.hierarchy)
        if node.level == "chapter"
    ]
    assert chapters == [("Orbits", 1, 1), ("Index", 2, 5)]


def _sections(structure) -> list[tuple[str, int, int]]:
    return [
        (node.number, node.pdf_start, node.pdf_end)
        for node in _flat(structure.hierarchy)
        if node.level in {"chapter", "section"}
    ]


def test_a_chapter_that_lists_its_sections_keeps_each_heading_where_its_text_starts():
    book = _Pages()
    book.add(1, "4 Orbits", 80, 180, w=300, h=40)
    listed = (
        "4.1 Kepler Orbits (Step 1)",
        "4.2 Perturbations, Drag, and Decay",
        "4.3 Transfers and Rendezvous (Steps 2 and 3)",
    )
    for index, title in enumerate(listed):
        book.add(1, title, 120, 300 + index * 50, w=500)
        if index == 0:
            book.add(1, "Two-body motion; conic sections", 160, 325, w=400)
    book.add(1, "Ordinary prose that opens the chapter after its list.", 80, 600, w=700)
    for pdf, title in ((2, listed[0]), (3, listed[1]), (4, listed[2])):
        book.add(pdf, title, 80, 200, w=500)
        book.add(pdf, "Ordinary prose of the section.", 80, 320, w=700)
    assert _sections(book.infer()) == [("4", 1, 4), ("4.1", 2, 2), ("4.2", 3, 3), ("4.3", 4, 4)]


def test_a_value_list_and_a_unit_cell_are_not_titles():
    book = _Pages()
    book.add(1, "5 Mass", 80, 180, w=300, h=40)
    book.add(1, "5.1 (kg)", 80, 300, w=120)
    book.add(1, "5.2 2.1, 3.4", 80, 400, w=120)
    book.add(1, "5.3 kg, the dry mass of the bus", 80, 500, w=500)
    assert _sections(book.infer()) == [("5", 1, 1)]


def _contents_column(book: _Pages, pdf: int, rows: list[str]) -> None:
    """A layout engine's contents column: one block, one printed line per line break."""
    from book_ocr.recovery.document.structure.lines import Line

    text = "\n".join(rows)
    book.lines.append(
        Line(
            block_id=f"p{pdf:04d}-b9999",
            pdf_page=pdf,
            text=" ".join(rows),
            raw=text,
            kind="body",
            x0=80,
            y0=200,
            x1=700,
            y1=200 + 30 * len(rows),
            page_width=1000,
            page_height=1400,
        )
    )


def test_a_contents_locator_between_roman_folios_stays_out_of_the_arabic_series():
    book = _Pages()
    book.add(1, "Contents", 80, 100, w=300)
    for pdf, folio in ((1, "iv"), (2, "19"), (3, "vi"), (4, "21"), (5, "22")):
        _page(book, pdf, folio)
    _contents_column(book, 2, ["1. Astronomy .... 12", "2. Rockets .... 19", "3. Orbits .... 21"])

    structure = book.infer()

    assert structure.contents_pages == [1, 2]
    assert _mapping(structure) == [
        (1, "iv", "observed"),
        (2, "v", "gap"),
        (3, "vi", "observed"),
        (4, "21", "observed"),
        (5, "22", "observed"),
    ]


def test_a_contents_column_read_as_one_block_lists_every_printed_line():
    book = _Pages()
    book.add(1, "Table of Contents", 80, 100, w=300)
    _contents_column(
        book,
        1,
        [
            "1. Orbits .... 1",
            "1.1 Kepler Orbits .... 1",
            "1.2 Perturbations .... 2",
            "2. Mass .... 3",
        ],
    )
    for pdf, printed, title in (
        (2, "1", "1 Orbits"),
        (3, "2", "1.2 Perturbations"),
        (4, "3", "2 Mass"),
    ):
        book.add(pdf, printed, 900, 40, w=40, h=20)
        book.add(pdf, title, 80, 200, w=400 if "." in title else 300, h=40)
        book.add(pdf, "1.2.1 Drag and Decay", 80, 300, w=400)
        book.add(pdf, "Ordinary prose of the page.", 80, 400, w=700)
    structure = book.infer()
    kinds = sorted({(item.kind, item.number) for item in structure.conflicts})
    # 1.1 is listed but has no heading; the subsections the contents never prints are no conflict.
    assert kinds == [("contents-without-heading", "1.1")]


def test_centered_opening_footer_requires_two_consecutive_headers():
    for following, expected in [(3, "observed"), (4, "front-matter")]:
        book = _Pages()
        _page(book, 1, None)
        book.add(1, "1", 480, 1300, w=40, h=20)
        _page(book, 2, "2")
        for pdf in range(3, 9):
            _page(book, pdf, str(following + pdf - 3))
        assert book.infer().pages[0].status == expected
