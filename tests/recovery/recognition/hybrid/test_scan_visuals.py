"""Residual printed ink on a scan reaches the review crops through publication."""

import json
from pathlib import Path

import pytest

from book_ocr.contracts.review import ReviewQueueEntry
from book_ocr.recovery.document.assets.boxes import Box, iou
from book_ocr.recovery.document.structure.build import build_structure
from book_ocr.recovery.ledger.io import read_ledger
from book_ocr.recovery.pipeline.config import RunRequest, load_request_file
from book_ocr.recovery.pipeline.runner import start_run
from book_ocr.recovery.publication.validate.check import validate_book
from book_ocr.recovery.publication.vault.build import build_vault
from book_ocr.recovery.recognition.hybrid.geometry import cover, proposed
from book_ocr.recovery.recognition.hybrid.ocr import OcrPage
from book_ocr.recovery.review.build import build_review_queue
from book_ocr.recovery.review.spans.markers import parse_markers
from book_ocr.testing.scan_visuals import (
    BLEED,
    CAPTION,
    DPI,
    DRAWING,
    ENTRY,
    ENTRY_FOLIO,
    LEADERS,
    READ_LINE,
    SHORT_LINE,
    write_scan_visuals,
)
from tests.paths import HYBRID_PROFILE

_PROFILE = HYBRID_PROFILE


def _pixels(coords: tuple[int, int, int, int]) -> Box:
    return Box(*(value * DPI / 72 for value in coords))


def test_scanned_index_routes_text_and_edge_ink_to_review(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    source = write_scan_visuals(tmp_path / "inputs" / "scan.pdf")
    lines = (
        proposed(_pixels((40, 46, 177, 64)), 0, READ_LINE),
        proposed(_pixels((115, 466, 310, 483)), 1, CAPTION),
    )
    monkeypatch.setattr(
        "book_ocr.recovery.recognition.hybrid.recover.recognize",
        lambda *_args: OcrPage(tuple((line,) for line in lines), lines),
    )
    request = RunRequest(source=source, **load_request_file(_PROFILE))
    run = start_run(request, tmp_path / "runs").run_dir
    build_structure(run)
    queue, _manifest = build_review_queue(run)
    vault = build_vault(run)
    stage = run / "pages/p0001/hybrid"
    visuals = json.loads((stage / "visuals/reading.json").read_text())["blocks"]
    (drawing,) = visuals
    bounds = Box(*(drawing[key] for key in ("x0", "y0", "x1", "y1")))
    assert iou(bounds, _pixels(DRAWING)) > 0.94
    (figure,) = json.loads((vault / "metadata/figure_assets.json").read_text())["figures"]
    assert (vault / figure["asset"]).is_file()
    notes = "\n".join(path.read_text() for path in (vault / "content").glob("*.md"))
    assert READ_LINE in notes and "Tracking diagram" in notes
    _check_unread(run, vault, notes, queue.entries)
    assert validate_book(vault, run).ok


def _check_unread(run: Path, vault: Path, notes: str, entries: list[ReviewQueueEntry]) -> None:
    marks = {mark.block_id: mark for mark in parse_markers(notes) if mark.kind == "unreadable"}
    unread = {entry.block_id: entry for entry in entries if entry.kind == "unreadable"}
    ledger = read_ledger(run / "pages/p0001/blocks.json")
    boxes = [block.region for block in ledger.blocks if block.block_id in unread]
    for coords in (ENTRY, ENTRY_FOLIO, LEADERS, SHORT_LINE, BLEED):
        assert any(
            cover(Box(box.x0, box.y0, box.x1, box.y1), _pixels(coords)) > 0.65 for box in boxes
        )
    for block_id, entry in unread.items():
        assert entry.crop and (run / entry.crop).is_file()
        assert marks[block_id].crop == entry.crop and (vault / entry.crop).is_file()
