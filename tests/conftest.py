"""Shared fixtures: a synthetic scan in its own directory, and a separate run root."""

from pathlib import Path

import pytest

from book_ocr.recovery.document.structure.build import build_structure
from book_ocr.recovery.review.build import build_review_queue
from book_ocr.testing import ontology_pages
from book_ocr.testing.scan import make_scan


@pytest.fixture
def scan_pdf(tmp_path: Path) -> Path:
    source_dir = tmp_path / "library"
    source_dir.mkdir()
    return make_scan(source_dir / "scan.pdf")


@pytest.fixture
def out_root(tmp_path: Path) -> Path:
    return tmp_path / "runs"


@pytest.fixture(scope="module")
def planted_run(tmp_path_factory: pytest.TempPathFactory) -> Path:
    root = tmp_path_factory.mktemp("ontology")
    library = root / "library"
    library.mkdir()
    pdf = ontology_pages.ontology_pdf(library / "planted.pdf")
    run = ontology_pages.ontology_run(pdf, root / "runs")
    build_review_queue(run)
    build_structure(run)
    return run
