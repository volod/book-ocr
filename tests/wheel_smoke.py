"""Run with an installed wheel from an empty working directory outside the checkout."""

import json
import os
import subprocess
import sys
from importlib.resources import files
from importlib.util import find_spec
from pathlib import Path

from book_ocr.contracts.markers import MARKER
from book_ocr.contracts.projection import (
    BOOK_OCR_PARSER,
    CITATION_SUFFIX,
    LOCAL_ONLY,
    REFERENCE_SIDECAR_SUFFIX,
    SOURCE_METADATA_SUFFIX,
    PdfCitations,
)
from book_ocr.contracts.references import BookReferences
from book_ocr.contracts.structure import ITEM_KINDS
from book_ocr.project.build import project_corpus
from book_ocr.render.build import RenderOptions, build_vault
from book_ocr.review.build import build_review_queue
from book_ocr.review.constants import CLEAR_DECISION
from book_ocr.review.decide import apply_review_decision
from book_ocr.review.io import read_queue
from book_ocr.runner import resume_run
from book_ocr.structure.build import build_structure
from book_ocr.testing.projected import PageFragment, write_projected_document
from book_ocr.testing.review_run import write_orphaned_queue
from book_ocr.testing.scan import make_scan
from book_ocr.testing.synthetic_book import begin, make_registry, write_scan
from book_ocr.validate.check import validate_book


def verify_projection(corpus: Path) -> tuple[int, int]:
    documents = sorted(corpus.glob("*.md"))
    markers = 0
    for doc in documents:
        text = doc.read_text(encoding="utf-8")
        citations = PdfCitations.model_validate_json(doc.with_suffix(CITATION_SUFFIX).read_bytes())
        assert citations.parser == BOOK_OCR_PARSER and citations.doc_id == doc.name
        assert citations.pages[0].char_start == 0 and citations.pages[-1].char_end == len(text)
        for previous, following in zip(citations.pages, citations.pages[1:], strict=False):
            assert previous.char_end == following.char_start
        refs = BookReferences.model_validate_json(
            doc.with_name(doc.name + REFERENCE_SIDECAR_SUFFIX).read_bytes()
        )
        assert refs.doc_id == doc.name
        assert all(row.kind in ITEM_KINDS for row in refs.technical_blocks)
        metadata = json.loads(doc.with_name(doc.name + SOURCE_METADATA_SUFFIX).read_bytes())
        assert metadata["licence"] == LOCAL_ONLY
        markers += len(MARKER.findall(text))
    return len(documents), markers


def verify_api(root: Path) -> None:
    scan = write_scan(root / "source" / "synthetic.pdf")
    registry = make_registry(kill=True)
    run = begin(scan, root / "recovery", registry)
    resumed = resume_run(run, registry=registry)
    assert resumed.outcomes.get("cached", 0) > 0 and resumed.manifest.n_pages == 11
    build_review_queue(run)
    build_structure(run)
    vault = build_vault(run, RenderOptions(output=root / "vault"))
    assert validate_book(vault, run).ok
    corpus = root / "corpus"
    project_corpus(run, corpus, licence=LOCAL_ONLY)
    assert verify_projection(corpus) == (5, 3)
    assert not project_corpus(run, corpus, licence=LOCAL_ONLY).revisions
    print(
        "API: 11 pages, interrupted and resumed, valid vault, 5 documents, 3 markers, 0 revisions"
    )


def verify_fixtures(root: Path) -> None:
    planted = root / "planted"
    write_projected_document(planted, [PageFragment(2, "p0002-b0000", "Planted gauge.")])
    assert verify_projection(planted) == (1, 0)
    queue = write_orphaned_queue(root / "orphan")
    assert read_queue(queue).entries[0].priors[0].reason == "block_changed"
    apply_review_decision(queue, 0, CLEAR_DECISION)


def command(*args: str | Path) -> str:
    result = subprocess.run(
        [str(Path(sys.executable).with_name("book-ocr")), *(str(arg) for arg in args)],
        check=True,
        capture_output=True,
        text=True,
    )
    return result.stdout


def verify_cli(root: Path) -> None:
    scan = make_scan(root / "source" / "small.pdf")
    configuration = root / "fixture.json"
    configuration.write_text(
        json.dumps(
            {
                "max_attempts": 1,
                "stages": [
                    {"name": "render"},
                    {"name": "fake-ocr", "params": {"fail_pages": [3]}},
                ],
            }
        )
    )
    assert "dry run ok" in command("run", scan, "--config", configuration, "--dry-run")
    assert not (root / ".data").exists()
    command("run", scan, "--config", configuration)
    (run,) = (root / ".data" / "book-ocr").iterdir()
    status = command("status", run, "--show", "open")
    assert "p0003" in status and "failed(1:" in status
    assert "cached 11" in command("run", "--resume", run)
    print("CLI: dry run, 6 pages, 1 planted failure, 11 cached stage results on resume")


def main() -> None:
    assert find_spec("llb") is None
    assert files("book_ocr").joinpath("py.typed").is_file()
    for asset in ("worksheet.html", "worksheet.css", "worksheet.js", "flow.js"):
        assert files("book_ocr.pilot_review").joinpath(asset).is_file()
    os.environ.pop("DATA_DIR", None)
    root = Path.cwd()
    verify_api(root)
    verify_fixtures(root)
    verify_cli(root)


if __name__ == "__main__":
    main()
