"""A printed page links where its text opens when exactly one page of the scan carries it."""

import re
from pathlib import Path

import pytest

from book_ocr.contracts.references import BookReferences, IndexEntry
from book_ocr.recovery.publication.projection.build import project_corpus
from book_ocr.recovery.publication.validate import validate_book
from tests.helpers.locator_book import SECTION_CAP, SPLIT_PDF, joined_book, locator_book
from tests.recovery.publication.vault.test_render import _vault

_INDEX_LINK = re.compile(r"\[(\d+)\]\(([^)#\s]+)#\^([A-Za-z0-9-]+)\)")


@pytest.fixture(scope="module")
def run(tmp_path_factory: pytest.TempPathFactory) -> Path:
    return locator_book(tmp_path_factory.mktemp("locators"))


@pytest.fixture(scope="module")
def vault(run: Path, tmp_path_factory: pytest.TempPathFactory) -> Path:
    return _vault(run, tmp_path_factory.mktemp("vault") / "vault", section_cap=SECTION_CAP)


def _index_links(vault: Path) -> dict[str, tuple[str, str]]:
    index = next(path for path in (vault / "content").glob("*_index_*.md"))
    return {
        token: (note, anchor)
        for token, note, anchor in _INDEX_LINK.findall(index.read_text(encoding="utf-8"))
    }


def test_the_split_page_links_the_note_that_prints_its_text(vault: Path) -> None:
    note, anchor = _index_links(vault)["12"]
    text = (vault / "content" / note).read_text(encoding="utf-8")
    after = text.split(f"^{anchor}\n", 1)[1]
    assert anchor == f"p{SPLIT_PDF:04d}-note-2"
    assert after.lstrip().startswith("The third passage")
    # The note before it holds only that page's header and folio under the plain page anchor.
    first = next(path for path in (vault / "content").glob("0001_*.md"))
    held = first.read_text(encoding="utf-8").split(f"^p{SPLIT_PDF:04d}\n", 1)[1]
    assert "[running-header]" in held and "The third passage" not in held
    assert validate_book(vault).ok


def test_fitted_and_settled_folios_link_and_repeated_or_missing_pages_stay_plain(
    vault: Path,
) -> None:
    links = _index_links(vault)
    assert {token: anchor for token, (_note, anchor) in links.items()} == {
        "10": "p0001",
        "11": "p0002",
        "12": "p0003-note-2",
        "20": "p0006",
    }
    index = next(path for path in (vault / "content").glob("*_index_*.md"))
    assert "nozzle, 13, 14, [20](" in index.read_text(encoding="utf-8")


def test_the_references_sidecar_marks_the_fitted_page(
    run: Path, tmp_path_factory: pytest.TempPathFactory
) -> None:
    out = tmp_path_factory.mktemp("corpus")
    project_corpus(run, out, "redistributable", language="en", section_cap=SECTION_CAP)
    entries = _index_entries(out)
    pages = {
        page.printed: (page.pdf_page, page.fitted) for entry in entries for page in entry.pages
    }
    assert pages == {"10": (1, False), "11": (2, True), "12": (3, False), "20": (6, False)}
    assert sorted(label for entry in entries for label in entry.unresolved) == ["13", "14"]


def _index_entries(root: Path) -> list[IndexEntry]:
    found: list[IndexEntry] = []
    for path in sorted(root.glob("*.md.references.json")):
        found.extend(BookReferences.model_validate_json(path.read_text(encoding="utf-8")).index)
    assert found
    return found


def test_the_projection_maps_a_page_where_a_cut_paragraph_reaches_its_text(
    tmp_path: Path,
) -> None:
    out = tmp_path / "corpus"
    project_corpus(
        joined_book(tmp_path), out, "redistributable", language="en", section_cap=SECTION_CAP
    )
    records = [
        BookReferences.model_validate_json(path.read_text(encoding="utf-8"))
        for path in sorted(out.glob("*.md.references.json"))
    ]
    pages = {
        page.printed: page.pdf_page for item in records for e in item.index for page in e.pages
    }
    assert pages == {"10": 1, "11": 2}
    cited = [row for item in records for row in item.citations if row.kind == "page"]
    assert [(row.key, row.outcome) for row in cited] == [("page 11", "resolved")]
    target = cited[0].target
    assert target is not None and target.block_id == "p0002-b0000"
