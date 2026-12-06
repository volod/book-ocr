"""Reader-facing page labels: the book's own page first, the PDF page beside it."""

import json
from pathlib import Path

from book_ocr.contracts.structure import DocumentStructure, PrintedPage
from book_ocr.recovery.document.structure.folios.page_labels import PageLabels, page_labels
from book_ocr.recovery.document.structure.io import structure_path
from tests.recovery.publication.vault.test_render import _markdown, _sample, _text, _vault

# PDF 1-2 unnumbered front matter, 3-4 roman, 5 an unnumbered plate, 6-7 arabic from 52.
_PAGES = (
    (1, None, "none", "front-matter"),
    (2, None, "none", "front-matter"),
    (3, "v", "roman", "observed"),
    (4, "vi", "roman", "observed"),
    (5, None, "none", "unnumbered"),
    (6, "52", "arabic", "observed"),
    (7, "53", "arabic", "gap"),
)


def _page(pdf: int, printed: str | None, scheme: str, status: str) -> PrintedPage:
    return PrintedPage(
        pdf_page=pdf,
        page_id=f"p{pdf:04d}",
        printed=printed,
        scheme=scheme,  # type: ignore[arg-type]
        status=status,  # type: ignore[arg-type]
        fallback=status == "gap",
    )


def _labels() -> PageLabels:
    structure = DocumentStructure.model_construct(pages=[_page(*row) for row in _PAGES])
    return page_labels(structure)


def test_a_page_reads_as_the_book_numbers_it_with_the_pdf_page_beside_it() -> None:
    labels = _labels()
    assert labels.page(1) == "front matter 1 (PDF 1)"
    assert labels.page(2) == "front matter 2 (PDF 2)"
    assert labels.page(3) == "p. v (PDF 3)"
    assert labels.page(5) == "unnumbered (PDF 5)"
    assert labels.page(6) == "p. 52 (PDF 6)"
    assert labels.page(7) == "p. 53 (PDF 7)"
    # A page the structure never saw keeps the PDF page alone.
    assert labels.page(99) == "PDF 99"


def test_a_span_joins_one_numbering_and_names_both_ends_across_two() -> None:
    labels = _labels()
    assert labels.span(6, 7) == "pp. 52-53 (PDF 6-7)"
    assert labels.span(3, 4) == "pp. v-vi (PDF 3-4)"
    assert labels.span(1, 4) == "front matter 1 to p. vi (PDF 1-4)"
    assert labels.span(4, 6) == "p. vi to p. 52 (PDF 4-6)"
    assert labels.span(5, 5) == "unnumbered (PDF 5)"
    assert labels.span(6, 99) == "PDF 6-99"


def test_the_vault_labels_pages_by_the_book_and_keeps_pdf_identity(tmp_path: Path) -> None:
    run = _sample(tmp_path)
    path = structure_path(run)
    record = json.loads(path.read_text(encoding="utf-8"))
    numbered = {1: ("v", "roman", "observed"), 2: ("vi", "roman", "observed")}
    for page in record["pages"]:
        printed, scheme, status = numbered.get(page["pdf_page"], ("52", "arabic", "observed"))
        page.update(printed=printed, scheme=scheme, status=status)
    path.write_text(json.dumps(record), encoding="utf-8")

    vault = _vault(run, tmp_path / "vault", page_fallback=True)
    body = _text(vault)
    navs = [
        line
        for note in _markdown(vault)
        for line in note.read_text(encoding="utf-8").splitlines()
        if line.startswith("[Contents]")
    ]
    assert any("[p. v (PDF 1)](" in nav and "#page=1)" in nav for nav in navs)
    assert any("[p. vi to p. 52 (PDF 2-3)](" in nav and "#page=2)" in nav for nav in navs)
    assert "[scan p. v](../source/pages/pdf0001_pv.png)" in body
    assert "PDF 1-1" not in body and ", printed " not in body
    # Identity stays on the PDF page: anchors and page images.
    assert "^p0001" in body and "^p0002" in body
    figures = (vault / "01_List_of_Figures.md").read_text(encoding="utf-8")
    assert ", p. v (PDF 1)" in figures
