"""A concept's index locators open the cited passage, and say why when they cannot."""

from pathlib import Path

import pytest
from pydantic import ValidationError

from book_ocr.knowledge.core.contracts.ontology import BookOntology, IndexLocator
from book_ocr.knowledge.ontology.build import build_ontology
from book_ocr.knowledge.recognition.check import recognition_cross_check
from tests.helpers.locator_book import SECTION_CAP, joined_book, locator_book
from tests.recovery.publication.vault.test_render import _vault


@pytest.fixture(scope="module")
def run(tmp_path_factory: pytest.TempPathFactory) -> Path:
    return locator_book(tmp_path_factory.mktemp("locators"))


@pytest.fixture(scope="module")
def record(run: Path) -> BookOntology:
    return build_ontology(run, section_cap=SECTION_CAP)


def _locators(record: BookOntology, key: str) -> list[tuple[str, int | None, bool]]:
    concept = next(item for item in record.concepts if item.key == key)
    return [(row.printed, row.pdf_page, row.fitted) for row in concept.index_locators]


def test_locators_map_read_fitted_split_and_settled_pages(record: BookOntology) -> None:
    assert _locators(record, "apoapsis") == [
        ("10", 1, False),
        ("11", 2, True),
        ("12", 3, False),
        ("12", 3, False),
    ]
    assert _locators(record, "nozzle") == [
        ("13", None, False),
        ("14", None, False),
        ("20", 6, False),
    ]


def test_a_fitted_locator_needs_its_page(record: BookOntology) -> None:
    row = next(item for item in record.concepts if item.key == "apoapsis").index_locators[1]
    with pytest.raises(ValidationError, match="fitted index locator"):
        IndexLocator.model_validate({**row.model_dump(), "pdf_page": None})


def test_the_concept_note_opens_the_cited_passage(
    run: Path, tmp_path_factory: pytest.TempPathFactory
) -> None:
    vault = _vault(run, tmp_path_factory.mktemp("vault") / "vault", section_cap=SECTION_CAP)
    apoapsis = (vault / "concepts" / "apoapsis.md").read_text(encoding="utf-8")
    nozzle = (vault / "concepts" / "nozzle.md").read_text(encoding="utf-8")
    assert "index cites p. 10, [p. 10 (PDF 1)](../content/0001_" in apoapsis
    assert "#^p0001) ([PDF 1](../source/book.pdf#page=1))" in apoapsis
    assert "#^p0002) ([PDF 2](../source/book.pdf#page=2)), folio fitted --" in apoapsis
    assert "index cites p. 12, [p. 12 (PDF 3)](../content/0002_" in apoapsis
    assert "#^p0003-note-2) ([PDF 3]" in apoapsis
    assert "#^p0006) ([PDF 6]" in nozzle
    assert "index cites p. 13, the scan holds p. 13 twice: [p. 13 (PDF 4)](" in nozzle
    assert "#^p0004), [p. 13 (PDF 5)](" in nozzle
    assert "index cites p. 14, not in the scan --" in nozzle
    assert "unmapped" not in apoapsis + nozzle


def test_mapping_gap_flags_cite_only_pages_the_scan_lacks_or_repeats(run: Path) -> None:
    flags, _alignment = recognition_cross_check(run)
    gaps = sorted(flag.observed for flag in flags if flag.reason == "mapping-gap")
    assert gaps == ["13", "14"]


def test_a_page_a_cut_paragraph_reaches_maps_where_its_text_opens(tmp_path: Path) -> None:
    run = joined_book(tmp_path)
    record = build_ontology(run, section_cap=SECTION_CAP)
    assert _locators(record, "periapsis") == [("10", 1, False), ("11", 2, False)]
    vault = _vault(run, tmp_path / "vault", section_cap=SECTION_CAP)
    note = (vault / "concepts" / "periapsis.md").read_text(encoding="utf-8")
    # The first note's cut piece opens PDF 2 in the vault but holds none of its text.
    assert "index cites p. 11, [p. 11 (PDF 2)](../content/0003_" in note
    assert "#^p0002-note-3) ([PDF 2]" in note
