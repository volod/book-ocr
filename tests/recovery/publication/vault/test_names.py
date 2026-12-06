"""One naming pattern for notes, scans, crops, and assets: part, section, title, book, PDF."""

import re
from pathlib import Path

from book_ocr.contracts.structure import DocumentStructure, StructureNode
from book_ocr.recovery.publication.vault.file_names import vault_names
from book_ocr.recovery.publication.vault.names import figure_asset
from tests.recovery.document.structure.test_page_labels import _page
from tests.recovery.publication.vault.test_render import _markdown, _node, _sample, _vault

# PDF 1-2 front matter, 3 preface (p. v), 4-6 chapter 1 (pp. 1-3), 7 references, 8 appendix C.
_PRINTED = (
    (1, None, "none", "front-matter"),
    (2, None, "none", "front-matter"),
    (3, "v", "roman", "observed"),
    (4, "1", "arabic", "observed"),
    (5, "2", "arabic", "observed"),
    (6, "3", "arabic", "observed"),
    (7, None, "none", "unnumbered"),
    (8, "4", "arabic", "gap"),
)


def _structure() -> tuple[DocumentStructure, dict[str, StructureNode]]:
    sub = _node(
        "book/chapter-1/section-1-2/subsection-1-2-1",
        "subsection",
        "1.2.1",
        "Great Pioneers",
        6,
        6,
        None,
    )
    section = _node(
        "book/chapter-1/section-1-2", "section", "1.2", "The History", 5, 6, None, [sub]
    )
    chapter = _node("book/chapter-1", "chapter", "1", "Introduction", 4, 6, None, [section])
    preface = _node("book/chapter-01", "chapter", "", "Preface", 3, 3, None)
    refs = _node("book/chapter-02", "chapter", "", "References", 7, 7, None)
    appendix = _node("book/chapter-c", "chapter", "C", "Keplerian Orbits", 8, 8, None)
    root = _node("book", "book", "", "Book", 1, 8, None, [preface, chapter, refs, appendix])
    structure = DocumentStructure.model_construct(
        pages=[_page(*row) for row in _PRINTED], hierarchy=root
    )
    nodes = {node.node_id: node for node in (root, preface, chapter, section, sub, refs, appendix)}
    return structure, nodes


def test_every_note_name_reads_part_section_title_book_pages_then_pdf_pages() -> None:
    structure, nodes = _structure()
    names = vault_names(structure)
    assert names.note(1, nodes["book"], 1, 3) == "0001_front_fm1-pv_pdf1-3"
    assert names.note(2, nodes["book/chapter-01"], 3, 3) == "0002_preface_pv_pdf3"
    assert names.note(3, nodes["book/chapter-1"], 4, 4) == "0003_ch01_introduction_p1_pdf4"
    section = nodes["book/chapter-1/section-1-2"]
    assert names.note(4, section, 5, 6) == "0004_ch01_1-2_the-history_p2-3_pdf5-6"
    sub = nodes["book/chapter-1/section-1-2/subsection-1-2-1"]
    assert names.note(5, sub, 6, 6) == "0005_ch01_1-2-1_great-pioneers_p3_pdf6"
    assert names.note(6, nodes["book/chapter-02"], 7, 7) == "0006_references_un_pdf7"
    assert names.note(7, nodes["book/chapter-c"], 8, 8) == "0007_app-c_keplerian-orbits_p4_pdf8"
    # Untitled pages after the first chapter are the book's, not front matter.
    assert names.note(8, nodes["book"], 7, 7) == "0008_book_un_pdf7"


def test_scans_crops_and_assets_carry_the_book_page_beside_the_padded_pdf_page() -> None:
    structure, nodes = _structure()
    names = vault_names(structure)
    assert names.page_image(5, "p0005") == "pdf0005_p2.png"
    assert names.page_image(1, "p0001") == "pdf0001_fm1.png"
    assert names.page_image(7, "p0007") == "pdf0007_un.png"
    assert names.crop(5, "p0005", "p0005-b0012", "formula") == "review/pdf0005_p2_b0012_formula.png"
    folder = names.asset_folder(nodes["book/chapter-1/section-1-2"])
    assert folder == "ch01_introduction"
    stem = names.page_stem(5, "p0005")
    assert figure_asset(folder, stem, 3, "figure", "1-5") == (
        "assets/ch01_introduction/pdf0005_p2_0003_figure_1-5.png"
    )
    assert names.asset_folder(nodes["book/chapter-02"]) == "references"


def test_the_vault_has_a_page_index_and_names_every_file_by_the_pattern(tmp_path: Path) -> None:
    vault = _vault(_sample(tmp_path), tmp_path / "vault", page_fallback=True)
    pattern = re.compile(r"^\d{4}_[a-z0-9-]+(_[a-z0-9-]+)*_p[a-z0-9-]+_pdf\d+(-\d+)?$")
    for note in _markdown(vault):
        assert pattern.match(note.stem), note.stem
    assert sorted(path.name for path in (vault / "source" / "pages").iterdir()) == [
        "pdf0001_p1.png",
        "pdf0002_p2.png",
    ]
    index = (vault / "05_Pages.md").read_text(encoding="utf-8")
    assert "| p. 2 | 2 | [1.1 Purpose](content/" in index
    assert "| [scan](source/pages/pdf0002_p2.png) |" in index
    assert "- [Pages and scan condition](05_Pages.md)" in (
        vault / "00_Table_of_Contents.md"
    ).read_text("utf-8")
