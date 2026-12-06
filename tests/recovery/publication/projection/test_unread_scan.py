"""Unread print on a scan reaches the corpus as markers, and a repeat run keeps its ids."""

import hashlib
from pathlib import Path

import pytest

from book_ocr.contracts.markers import MARKER
from book_ocr.contracts.projection import PdfCitations
from book_ocr.recovery.document.assets.boxes import Box
from book_ocr.recovery.document.structure.build import build_structure
from book_ocr.recovery.pipeline.config import RunRequest, load_request_file
from book_ocr.recovery.pipeline.runner import start_run
from book_ocr.recovery.publication.projection.build import project_corpus
from book_ocr.recovery.publication.vault.build import build_vault
from book_ocr.recovery.recognition.hybrid.geometry import proposed
from book_ocr.recovery.recognition.hybrid.ocr import OcrPage
from book_ocr.recovery.review.build import build_review_queue
from book_ocr.testing.scan_visuals import CAPTION, DPI, READ_LINE, write_scan_visuals
from tests.paths import HYBRID_PROFILE

_PROFILE = HYBRID_PROFILE
_READ = (((40, 46, 177, 64), READ_LINE), ((115, 466, 310, 483), CAPTION))


def _scan_run(tmp: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    source = write_scan_visuals(tmp / "inputs" / "scan.pdf")
    lines = tuple(
        proposed(Box(*(value * DPI / 72 for value in box)), index, text)
        for index, (box, text) in enumerate(_READ)
    )
    monkeypatch.setattr(
        "book_ocr.recovery.recognition.hybrid.recover.recognize",
        lambda *_args: OcrPage(tuple((line,) for line in lines), lines),
    )
    request = RunRequest(source=source, **load_request_file(_PROFILE))
    return start_run(request, tmp / "runs").run_dir


def _corpus_markers(corpus: Path) -> tuple[set[str], set[str]]:
    tokens = {
        match.group(2)
        for path in corpus.glob("*.md")
        for match in MARKER.finditer(path.read_text())
    }
    cited = set()
    for sidecar in corpus.glob("*.citations.json"):
        record = PdfCitations.model_validate_json(sidecar.read_text())
        cited |= {
            str(mark["block_id"])
            for page in record.pages
            if page.page == 1
            for block in page.blocks
            for mark in block["markers"]
        }
    return tokens, cited


def test_every_unread_scan_region_is_a_corpus_marker(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    run = _scan_run(tmp_path, monkeypatch)
    build_structure(run)
    queue, _manifest = build_review_queue(run)
    build_vault(run)
    corpus = project_corpus(run, run / "corpus", "local-only", language="en").out_dir
    unread = {entry.block_id for entry in queue.entries if entry.kind == "unreadable"}
    assert len(unread) >= 5
    tokens, cited = _corpus_markers(corpus)
    # An omission must stay visible to a corpus reader, not only in the vault and queue.
    assert unread <= tokens
    assert unread <= cited
    text = "\n".join(path.read_text() for path in corpus.glob("*.md"))
    assert READ_LINE in text and "Uncovered index entry" not in text


def test_a_repeat_scan_run_keeps_unread_block_ids_and_readings(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    digests = []
    for name in ("first", "second"):
        run = _scan_run(tmp_path / name, monkeypatch)
        stage = run / "pages/p0001"
        digests.append(
            {
                rel: hashlib.sha256((stage / rel).read_bytes()).hexdigest()
                for rel in ("hybrid/ocr/reading.json", "hybrid/visuals/reading.json", "blocks.json")
            }
        )
    assert digests[0] == digests[1]
