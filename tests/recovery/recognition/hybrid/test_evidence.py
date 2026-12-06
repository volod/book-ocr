"""Recovery seams for partial overlap and ambiguous visual evidence."""

from pathlib import Path

import numpy as np
import pymupdf
import pytest

from book_ocr.recovery.document.assets.boxes import Box
from book_ocr.recovery.document.structure.build import build_structure
from book_ocr.recovery.ledger.assemble import assemble
from book_ocr.recovery.pipeline.config import RunRequest, load_request_file
from book_ocr.recovery.pipeline.runner import start_run
from book_ocr.recovery.publication.validate.check import validate_book
from book_ocr.recovery.publication.vault.build import build_vault
from book_ocr.recovery.recognition.engines.protocol import EngineRead
from book_ocr.recovery.recognition.hybrid import HYBRID_STAGE, ORIGINAL, PARTIAL_OCR, PDF_NATIVE
from book_ocr.recovery.recognition.hybrid.geometry import proposed
from book_ocr.recovery.review.build import build_review_queue
from tests.paths import HYBRID_PROFILE

_PROFILE = HYBRID_PROFILE


def test_partial_ocr_match_keeps_one_passage_and_raw_fragment() -> None:
    native = proposed(Box(40, 60, 330, 80), 0, "The valve remains open while the pump runs.")
    partial = proposed(Box(65, 62, 114, 78), 0, "valve")
    ocr = proposed(Box(340, 62, 600, 78), 1, "Water passes through the next ring.")
    ledger = assemble(
        "p0001",
        1,
        700,
        900,
        [
            EngineRead(PDF_NATIVE, None, ORIGINAL, HYBRID_STAGE, (native,)),
            EngineRead("tesseract", None, ORIGINAL, HYBRID_STAGE, (partial, ocr)),
        ],
    )
    assert len(ledger.blocks) == 2
    first, second = ledger.blocks
    assert [(read.variant, read.text) for read in first.readings] == [
        (ORIGINAL, native.text),
        (PARTIAL_OCR, partial.text),
    ]
    assert not first.uncertainty
    assert second.readings[0].text == ocr.text


def test_competing_figure_captions_are_kept_for_review(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from book_ocr.recovery.recognition.hybrid.ocr import OcrPage

    source = tmp_path / "input" / "ambiguity.pdf"
    source.parent.mkdir()
    with pymupdf.open() as pdf:
        page = pdf.new_page(width=400, height=500)
        page.draw_rect(pymupdf.Rect(105, 180, 295, 300), color=(0.2, 0.4, 0.1), width=3)
        page.insert_text((108, 166), "Figure 5-1 Upper caption", fontsize=14)
        page.insert_text((108, 325), "Figure 5-2 Lower caption", fontsize=14)
        pdf.save(source)
    monkeypatch.setattr(
        "book_ocr.recovery.recognition.hybrid.recover.recognize", lambda *_args: OcrPage()
    )
    run = start_run(RunRequest(source=source, **load_request_file(_PROFILE)), tmp_path / "runs")
    build_structure(run.run_dir)
    queue, _ = build_review_queue(run.run_dir)
    (entry,) = queue.entries
    assert entry.kind == "low-confidence" and entry.crop
    vault = build_vault(run.run_dir)
    notes = "\n".join(path.read_text() for path in (vault / "content").glob("*.md"))
    assert "![[assets/" in notes
    assert "Upper caption" in notes and "Lower caption" in notes
    assert validate_book(vault, run.run_dir).ok


def test_solid_native_image_can_be_reused(tmp_path: Path) -> None:
    source = tmp_path / "input" / "solid.pdf"
    source.parent.mkdir()
    pixels = np.empty((160, 220, 3), dtype=np.uint8)
    pixels[:] = (80, 20, 130)
    with pymupdf.open() as pdf:
        page = pdf.new_page(width=400, height=500)
        pixmap = pymupdf.Pixmap(pymupdf.csRGB, 220, 160, pixels.tobytes(), False)
        page.insert_image(pymupdf.Rect(60, 60, 170, 140), pixmap=pixmap)
        pdf.save(source)
    result = start_run(RunRequest(source=source, **load_request_file(_PROFILE)), tmp_path / "runs")
    stage = result.run_dir / "pages" / "p0001" / HYBRID_STAGE
    assets = list(stage.glob("image-*.png"))
    assert len(assets) == 1
    assert pymupdf.Pixmap(assets[0]).samples == pixels.tobytes()
