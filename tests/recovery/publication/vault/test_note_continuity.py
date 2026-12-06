"""A sentence across a page break at a note boundary reads whole, or carries both links."""

import re
from pathlib import Path

from book_ocr.contracts.blocks import Block, Region
from book_ocr.recovery.publication.validate import validate_book
from book_ocr.recovery.publication.vault.notes.segment import pack
from book_ocr.recovery.publication.vault.text.continuity import Cut, note_cuts
from book_ocr.recovery.publication.vault.types import RenderBlock, Unit
from tests.recovery.publication.vault.test_render import (
    _H,
    _W,
    _adopted,
    _block,
    _config,
    _node,
    _printed,
    _save_page,
    _sha,
    _vault,
    _write_structure,
)

_OPEN_ONE = "The first section opens with a sentence that runs on past the foot of"
_TAIL_ONE = "the page and finishes at the top of the next page."
_OPEN_TWO = "The second section ends with a sentence that also runs on past the end of"
_TAIL_TWO = "its page and resumes below the heading that the layout placed above it."
_LINK = re.compile(r"\[([^\]]*)\]\(([^)\s#]+)#\^([A-Za-z0-9-]+)\)")


def _para(pdf: int, ordinal: int, text: str, y: float) -> Block:
    made = _block(pdf, ordinal, "body", text, y)
    region = Region(x0=80, y0=y, x1=720, y1=y + 60, width=_W, height=_H)
    return made.model_copy(update={"paragraph": True, "region": region})


def _run(tmp: Path) -> Path:
    """1.1's sentence turns the page before 1.2's heading; 1.2's turns it after 1.3's."""
    run = tmp / "run"
    pdf = run / "source" / "book.pdf"
    pdf.parent.mkdir(parents=True, exist_ok=True)
    pdf.write_bytes(b"%PDF-1.4\n%continuity\n")
    _config(run, pdf, [1, 2, 3])
    pages = [
        [
            _block(1, 0, "heading", "1 Introduction", 40),
            _block(1, 1, "heading", "1.1 Purpose", 120),
            _para(1, 2, _OPEN_ONE, 1000),
        ],
        [
            _para(2, 0, _TAIL_ONE, 60),
            _block(2, 1, "heading", "1.2 Scope", 300),
            _para(2, 2, _OPEN_TWO, 1000),
        ],
        [_block(3, 0, "heading", "1.3 Limits", 40), _para(3, 1, _TAIL_TWO, 200)],
    ]
    for blocks in pages:
        _save_page(run, 3, blocks, [_adopted(item) for item in blocks], True)
    sections = [
        _node("book/chapter-1/section-1-1", "section", "1.1", "Purpose", 1, 1, "p0001-b0001"),
        _node("book/chapter-1/section-1-2", "section", "1.2", "Scope", 2, 2, "p0002-b0001"),
        _node("book/chapter-1/section-1-3", "section", "1.3", "Limits", 3, 3, "p0003-b0000"),
    ]
    chapter = _node("book/chapter-1", "chapter", "1", "Introduction", 1, 3, "p0001-b0000")
    chapter = chapter.model_copy(update={"children": sections})
    root = _node("book", "book", "", "Book", 1, 3, None, [chapter])
    _write_structure(run, _sha(pdf), [_printed(page) for page in (1, 2, 3)], root, [])
    return run


def _note(vault: Path, part: str) -> tuple[str, str]:
    found = [path for path in (vault / "content").glob("*.md") if part in path.name]
    assert len(found) == 1, found
    return found[0].name, found[0].read_text(encoding="utf-8")


def test_a_sentence_reads_whole_where_no_heading_lies_between(tmp_path: Path) -> None:
    vault = _vault(_run(tmp_path), tmp_path / "vault")
    names = sorted(path.name for path in (vault / "content").glob("*.md"))
    _name, purpose = _note(vault, "_1-1_")
    assert f"{_OPEN_ONE} {_TAIL_ONE}" in purpose
    # The top of PDF 2 belongs to 1.1, so no chapter-level note holds it.
    assert not any("_ch01_introduction_" in name and "pdf2" in name for name in names)
    assert "Continues in" not in purpose
    assert validate_book(vault).ok


def test_a_heading_between_the_halves_links_both_ways(tmp_path: Path) -> None:
    vault = _vault(_run(tmp_path), tmp_path / "vault")
    scope_name, scope = _note(vault, "_1-2_")
    limits_name, limits = _note(vault, "_1-3_")
    ahead = scope.index("*Continues in* ")
    assert scope.index(_OPEN_TWO) < ahead
    label, target, anchor = _LINK.findall(scope[ahead:])[0]
    assert (label, target) == ("1.3 Limits, p. 3 (PDF 3)", limits_name)
    assert f"^{anchor}" in limits
    back = limits.index("*Continued from* ")
    assert limits.index("1.3 Limits") < back < limits.index(_TAIL_TWO)
    label, target, anchor = _LINK.findall(limits[back:])[0]
    assert (label, target) == ("1.2 Scope, p. 2 (PDF 2)", scope_name)
    assert f"^{anchor}" in scope
    assert validate_book(vault).ok


def _unit(page: int, text: str, flow: str = "passage", role: str = "paragraph") -> Unit:
    block = RenderBlock(page, f"p{page:04d}", 0, 0, "body", "body", "", "", text, None, None)
    return Unit(role, (block,), text, False, flow=flow)


def test_a_length_split_moves_the_open_passages_and_leaves_what_lies_between() -> None:
    first = _unit(1, "A whole paragraph that ends its sentence here.")
    opened = _unit(1, "A second paragraph that runs on past the foot of")
    figure = _unit(1, "", flow="figure", role="figure")
    middle = _unit(1, "the column and on, as a third paragraph does, past")
    furniture = _unit(1, "12", flow="furniture", role="page-number")
    tail = _unit(2, "the page and finishes on the next one.")
    parts = pack([first, opened, figure, middle, furniture, tail], cap=150)
    assert parts == [[first, figure, furniture], [opened, middle, tail]]


def _cites(text: str) -> frozenset[tuple[str, str]]:
    found = re.match(r"Table (\d+-\d+)", text)
    return frozenset({("table", found.group(1))}) if found else frozenset()


def test_a_capital_opening_or_a_list_is_not_a_continuation() -> None:
    opened = _unit(1, "A paragraph that seems to run on past the foot of")
    fresh = _unit(2, "Another paragraph opens with a capital letter here.")
    listed = _unit(2, "the entry of a list that follows the open passage.", flow="list")
    rest = _unit(2, "the rest of the sentence is here.")
    assert note_cuts([[opened], [fresh]], [True, True]) == []
    assert note_cuts([[opened], [listed, rest]], [True, True]) == []
    assert pack([opened, fresh], cap=60) == [[opened], [fresh]]
    # An index never continues a passage: its entries end without a full stop.
    assert note_cuts([[opened], [rest]], [False, True]) == []


def test_a_list_entry_or_a_citation_opening_continues_across_notes() -> None:
    entry = _unit(1, "- the parties undertake not to engage in any hostile use of", flow="list")
    rest = _unit(2, "environmental modification techniques with lasting effects.")
    based = _unit(1, "We will need about 1,330 Whr for the eclipse. Based on")
    cited = _unit(2, "Table 21-18 with a lithium-ion battery, we need eleven kilograms.")
    assert note_cuts([[entry], [rest]], [True, True]) == [Cut((0, 0), (1, 0))]
    assert note_cuts([[based], [cited]], [True, True]) == []
    assert note_cuts([[based], [cited]], [True, True], _cites) == [Cut((0, 0), (1, 0))]
    name = _unit(1, "- Spacecraft must limit their Equivalent Isotropically", flow="list")
    power = _unit(2, "Radiated Power (EIRP) so as to not exceed this level at the ground.")
    debris = _unit(1, "- Want to minimize the accumulation of orbital debris", flow="list")
    fresh = _unit(2, "Most operational missions fall into one of two orbit classes.")
    assert note_cuts([[name], [power]], [True, True]) == [Cut((0, 0), (1, 0))]
    assert note_cuts([[debris], [fresh]], [True, True]) == []
    # A chapter outline ends in a title; the next section's first sentence is no part of it.
    outline = _unit(1, "Why Is Space Expensive; Other Launch Cost Issues")
    heading = _unit(2, "1.6 Sources of More Information", flow="heading", role="heading")
    opening = _unit(2, "Space Mission Engineering is a broad and growing field of study.")
    assert note_cuts([[outline], [heading, opening]], [True, True]) == []
    # A caption whose label was read as a bullet is passed, and never opens a cut.
    above = _unit(1, "Pointing is so stringent that a separate, articulated platform is")
    remnant = _unit(1, "- 19-8. Slewing Requirements. Agility can demand larger", flow="list")
    rest = _unit(1, "necessary. An articulated platform can perform scanning operations.")
    assert note_cuts([[above, remnant], [rest]], [True, True]) == [Cut((0, 0), (1, 0))]
