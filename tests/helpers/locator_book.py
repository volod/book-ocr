"""A planted book whose index cites every kind of printed page a locator can meet.

PDF 1 is printed p. 10, read. PDF 2 is p. 11, fitted: no folio was read there, but the read
folios on both sides fix it. PDF 3 is p. 12, read, and split at the section cap: its running
header and folio close chapter 1's first note, and its text opens the second. PDF 4 and PDF 5 both carry p. 13: the
scan holds that page twice. Printed pp. 14-19 are not in the scan. PDF 6 is p. 20, read once,
though a stray numeral elsewhere also claimed 20, so the structure lists it as an ambiguous
folio. PDF 7 is the index.

`joined_book` is a second, smaller plant: a paragraph runs from PDF 1 onto PDF 2 and is cut at the
section cap, so the vault opens PDF 2 before a piece that holds none of its text. No text is a
real book's.
"""

from pathlib import Path

from book_ocr.contracts.blocks import Block, Region
from book_ocr.contracts.structure import PrintedPage, StructureNode
from tests.recovery.publication.vault.test_render import (
    _H,
    _W,
    _adopted,
    _block,
    _config,
    _node,
    _save_page,
    _sha,
    _write_structure,
)

PAGES = 7
# Small enough that PDF 3's text no longer fits chapter 1's first note, while its furniture does.
SECTION_CAP = 400
READ = {"10": 1, "12": 3, "20": 6}
FITTED = {"11": 2}
REPEATED = "13"
MISSING = "14"
SPLIT_PDF = 3
INDEX_TEXT = "Index\napoapsis, 10, 11, 12\n  burn time, 12\nnozzle, 13, 14, 20\n"
_BODY = (
    "The {0} passage of the planted book carries enough plain words to fill one paragraph of "
    "the page, so the vault and the projection both hold it as printed text."
)


def locator_book(tmp: Path) -> Path:
    """The planted run: ledger, resolved text, and structure, ready to render or project."""
    run = tmp / "locator-run"
    pdf = run / "source" / "book.pdf"
    pdf.parent.mkdir(parents=True)
    pdf.write_bytes(b"%PDF-1.4\n%locators\n")
    _config(run, pdf, list(range(1, PAGES + 1)))
    for blocks in _pages().values():
        _save_page(run, PAGES, blocks, [_adopted(item) for item in blocks], False)
    _write_structure(run, _sha(pdf), _labels(), _hierarchy(), [])
    _list_ambiguous(run, "20")
    return run


def _pages() -> dict[int, list[Block]]:
    return {
        1: [
            _block(1, 0, "heading", "1 Orbits", 40),
            _block(1, 1, "body", _BODY.format("first"), 120),
            _block(1, 2, "page-number", "10", 1100),
        ],
        2: [_block(2, 0, "body", _BODY.format("second"), 120)],
        3: [
            _block(3, 0, "running-header", "Orbits", 20),
            _block(3, 1, "page-number", "12", 30),
            _block(3, 2, "body", _BODY.format("third"), 160),
        ],
        4: [
            _block(4, 0, "heading", "2 Thrust", 40),
            _block(4, 1, "body", _BODY.format("fourth"), 120),
            _block(4, 2, "page-number", "13", 1100),
        ],
        5: [
            _block(5, 0, "body", _BODY.format("fourth"), 120),
            _block(5, 1, "page-number", "13", 1100),
        ],
        6: [
            _block(6, 0, "body", _BODY.format("sixth"), 120),
            _block(6, 1, "page-number", "20", 1100),
        ],
        7: [
            _block(7, 0, "heading", "Index", 40),
            _block(7, 1, "body", INDEX_TEXT.removeprefix("Index\n"), 120),
        ],
    }


def _labels() -> list[PrintedPage]:
    printed = {1: "10", 2: "11", 3: "12", 4: "13", 5: "13", 6: "20", 7: "21"}
    return [
        PrintedPage(
            pdf_page=pdf,
            page_id=f"p{pdf:04d}",
            printed=label,
            scheme="arabic",
            status="gap" if label in FITTED else "observed",
            block_id=None,
            fallback=label in FITTED,
        )
        for pdf, label in printed.items()
    ]


def _hierarchy() -> StructureNode:
    first = _node("book/chapter-1", "chapter", "1", "Orbits", 1, 3, "p0001-b0000")
    second = _node("book/chapter-2", "chapter", "2", "Thrust", 4, 6, "p0004-b0000")
    index = _node("book/index", "chapter", "", "Index", 7, 7, "p0007-b0000")
    return _node("book", "book", "", "Book", 1, PAGES, None, [first, second, index])


def _list_ambiguous(run: Path, label: str) -> None:
    """The structure lists ``label`` as claimed twice, as a stray numeral makes it."""
    path = run / "metadata" / "document_structure.json"
    text = path.read_text(encoding="utf-8")
    path.write_text(
        text.replace('"ambiguous_folios": []', f'"ambiguous_folios": ["{label}"]'),
        encoding="utf-8",
    )


# A paragraph that runs from PDF 1 onto PDF 2 and is cut at the section cap, so the cut piece
# in the first note holds none of PDF 2's text, though the vault opens PDF 2 there too.
JOINED_PAGES = 4
JOINED_OPEN = " ".join(["The joined passage opens on the first page and runs on"] * 9) + " past"
JOINED_TAIL = "the foot of the page and finishes, with its own words, at the top of the second."
JOINED_INDEX = "Index\nperiapsis, 10, 11\n"
JOINED_CITE = "Burn data for the transfer are on p. 11."


def joined_book(tmp: Path) -> Path:
    """Printed pp. 10-13 on PDF 1-4: the joined paragraph, a page that cites p. 11, the index."""
    run = tmp / "joined-run"
    pdf = run / "source" / "book.pdf"
    pdf.parent.mkdir(parents=True)
    pdf.write_bytes(b"%PDF-1.4\n%joined\n")
    _config(run, pdf, list(range(1, JOINED_PAGES + 1)))
    pages = [
        [_block(1, 0, "heading", "1 Orbits", 40), _para(1, 1, JOINED_OPEN, 1000)],
        [_para(2, 0, JOINED_TAIL, 60)],
        [_block(3, 0, "heading", "2 Thrust", 40), _block(3, 1, "body", JOINED_CITE, 120)],
        [
            _block(4, 0, "heading", "Index", 40),
            _block(4, 1, "body", JOINED_INDEX.removeprefix("Index\n"), 120),
        ],
    ]
    for blocks in pages:
        _save_page(run, JOINED_PAGES, blocks, [_adopted(item) for item in blocks], False)
    labels = [
        PrintedPage(
            pdf_page=pdf_page,
            page_id=f"p{pdf_page:04d}",
            printed=str(9 + pdf_page),
            scheme="arabic",
            status="observed",
            block_id=None,
            fallback=False,
        )
        for pdf_page in range(1, JOINED_PAGES + 1)
    ]
    first = _node("book/chapter-1", "chapter", "1", "Orbits", 1, 2, "p0001-b0000")
    second = _node("book/chapter-2", "chapter", "2", "Thrust", 3, 3, "p0003-b0000")
    index = _node("book/index", "chapter", "", "Index", 4, 4, "p0004-b0000")
    root = _node("book", "book", "", "Book", 1, JOINED_PAGES, None, [first, second, index])
    _write_structure(run, _sha(pdf), labels, root, [])
    return run


def _para(pdf: int, ordinal: int, text: str, y: float) -> Block:
    made = _block(pdf, ordinal, "body", text, y)
    region = Region(x0=80, y0=y, x1=720, y1=y + 60, width=_W, height=_H)
    return made.model_copy(update={"paragraph": True, "region": region})
