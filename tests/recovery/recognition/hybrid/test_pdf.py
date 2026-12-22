"""Hybrid evidence survives the normal API, CLI, review, and publication entry points."""

import importlib
import json
import shutil
from pathlib import Path

import numpy as np
import pymupdf
import pytest
from typer.testing import CliRunner

from book_ocr.cli import book_app
from book_ocr.contracts.projection import PdfCitations
from book_ocr.contracts.resolve import ResolvedBlock
from book_ocr.contracts.run import BookStageSpec
from book_ocr.recovery.document.structure.build import build_structure
from book_ocr.recovery.evaluation.metrics.layout.geometry import Box, intersection_over_union
from book_ocr.recovery.ledger.io import read_ledger
from book_ocr.recovery.pipeline.config import RunRequest, load_request_file
from book_ocr.recovery.pipeline.runner import resume_run, start_run
from book_ocr.recovery.publication.projection.build import project_corpus
from book_ocr.recovery.publication.validate.check import validate_book
from book_ocr.recovery.publication.vault.build import RenderOptions, build_vault
from book_ocr.recovery.recognition.engines.protocol import Proposed
from book_ocr.recovery.recognition.hybrid import PDF_HIDDEN, PDF_NATIVE, PDF_SUSPECT
from book_ocr.recovery.recognition.hybrid.geometry import proposed
from book_ocr.recovery.recognition.hybrid.ocr import OcrPage
from book_ocr.recovery.resolve.io import read_resolved
from book_ocr.recovery.review.build import build_review_queue
from book_ocr.recovery.stages import StageContext, StageRegistry, StageResult, default_registry
from book_ocr.recovery.stages.hybrid import HybridStage
from book_ocr.testing.pdf_recognition import COLUMN_ORDER, LINES, TABLE, write_controls
from book_ocr.testing.stages import SimulatedKill
from tests.helpers.corpus import document_path
from tests.paths import HYBRID_PROFILE
from tests.recovery.recognition.hybrid.fixture import (
    CAPTIONS,
    DPI,
    NATIVE_BODY,
    NATIVE_IMAGE,
    RASTER_BODY,
    SCAN_FIGURE,
    STALE_LAYER,
    VECTOR,
    WRONG_LAYER,
    write_hybrid,
)

_PROFILE = HYBRID_PROFILE
_HYBRID = importlib.import_module("book_ocr.recovery.recognition.hybrid.recover")


def test_mixed_resume_publication(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    pdf = write_hybrid(tmp_path / "inputs" / "hybrid.pdf")
    request = _request(pdf)
    monkeypatch.setattr(_HYBRID, "recognize", _recognize)
    clean = start_run(request, tmp_path / "clean").run_dir
    partial = tmp_path / "interrupted"
    registry = default_registry()
    disrupted = StageRegistry(
        _Interrupt() if name == "hybrid" else registry.get(name) for name in registry.names()
    )
    with pytest.raises(SimulatedKill):
        start_run(request, tmp_path, disrupted, run_dir=partial)
    assert (partial / "pages" / "p0002" / ".hybrid.partial").is_dir()
    outcome = resume_run(partial)
    # Each page's render and signals were committed before the kill; one hybrid read was too.
    assert outcome.outcomes == {"cached": 9, "ran": 11}
    assert not (partial / "pages" / "p0002" / ".hybrid.partial").exists()
    _ledger(clean)
    original = _publish(clean)
    resumed = _publish(partial)
    _check_assets(resumed[0])
    _check_offsets(*resumed)
    assert _published_bytes(original[0]) == _published_bytes(resumed[0])
    assert _published_bytes(original[1]) == _published_bytes(resumed[1])


def test_missing_ocr_keeps_visible_native_and_queues_raster(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    pdf = write_hybrid(tmp_path / "inputs" / "hybrid.pdf")
    monkeypatch.setattr(_HYBRID, "recognize", lambda *_args: OcrPage(error="missing language"))
    request = _request(pdf, pages="1")
    run = start_run(request, tmp_path / "run").run_dir
    assert NATIVE_BODY in [entry.text for entry in _resolved(run, 1)]
    stage = json.loads((run / "pages/p0001/hybrid/stage.json").read_text())
    assert stage["meta"]["ocr_error"] == "missing language"
    queue, _manifest = build_review_queue(run)
    assert any(entry.pdf_link.endswith("#page=1") and entry.crop for entry in queue.entries)


def test_visible_pdf_ocr_conflict_is_held_open(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = tmp_path / "input" / "conflict.pdf"
    path.parent.mkdir()
    with pymupdf.open() as doc:
        page = doc.new_page(width=550, height=700)
        page.draw_rect(pymupdf.Rect(20, 20, 530, 650), fill=(0.96, 0.96, 0.96))
        pix = pymupdf.Pixmap(pymupdf.csGRAY, 4, 4, bytes([240] * 16), False)
        page.insert_image(pymupdf.Rect(60, 60, 350, 115), pixmap=pix, keep_proportion=False)
        page.insert_text((70, 90), NATIVE_BODY, fontsize=15)
        doc.save(path)
    raster = proposed(_asset_box((70, 73, 246, 94)), 0, "The glue channel reads 41.")
    monkeypatch.setattr(_HYBRID, "recognize", lambda *_args: OcrPage(((raster,),), (raster,)))
    run = start_run(_request(path), tmp_path / "run").run_dir
    ledger = read_ledger(run / "pages/p0001/blocks.json")
    (body,) = (block for block in ledger.blocks if block.kind == "body")
    assert {reading.text for reading in body.readings} == {NATIVE_BODY, raster.text}
    queue, _ = build_review_queue(run)
    opened = [entry for entry in queue.entries if entry.block_id == body.block_id]
    assert {entry.raw_text for entry in opened} == {"b", "2"}
    assert {entry.candidate for entry in opened} == {"g", "1"}


@pytest.mark.skipif(shutil.which("tesseract") is None, reason="Tesseract CLI is optional")
def test_real_ocr_cli_paired_controls(tmp_path: Path) -> None:
    paths = write_controls(tmp_path / "controls")
    paired = tmp_path / "controls" / "paired.pdf"
    with pymupdf.open() as doc:
        for pdf in paths.values():
            with pymupdf.open(pdf) as source:
                doc.insert_pdf(source)
        doc.save(paired)
    out = tmp_path / "runs"
    result = CliRunner().invoke(
        book_app, ["run", str(paired), "--config", str(_PROFILE), "--out-dir", str(out)]
    )
    assert result.exit_code == 0, result.output
    (run,) = out.iterdir()
    expected = [LINES[index].text for index in COLUMN_ORDER]
    expected.append("\n".join(" | ".join(row) for row in TABLE))
    for page in (1, 2, 3):
        assert [entry.text for entry in _resolved(run, page)] == expected


def _request(path: Path, pages: str = "1-") -> RunRequest:
    stages = load_request_file(_PROFILE)["stages"]
    render = BookStageSpec(name="render", params={"dpi": DPI, "colorspace": "rgb"})
    return RunRequest(source=path, pages=pages, stages=(render, *stages[1:]))


def _resolved(run: Path, page: int) -> list[ResolvedBlock]:
    return read_resolved(run / "pages" / f"p{page:04d}" / "resolved.json").blocks


def _ledger(run: Path) -> None:
    ledger = read_ledger(run / "pages/p0001/blocks.json")
    assert {
        r.text for block in ledger.blocks for r in block.readings if r.variant == PDF_HIDDEN
    } == {WRONG_LAYER}
    assert {
        r.text for block in ledger.blocks for r in block.readings if r.variant == PDF_SUSPECT
    } == {STALE_LAYER}
    bodies = [
        entry for entry in _resolved(run, 1) if entry.primary_text in {NATIVE_BODY, RASTER_BODY}
    ]
    assert [(entry.text, entry.engine) for entry in bodies] == [
        (NATIVE_BODY, PDF_NATIVE),
        (RASTER_BODY, "tesseract"),
    ]


def _publish(run: Path) -> tuple[Path, Path]:
    build_structure(run)
    queue, manifest = build_review_queue(run)
    assert {row.pdf_page for row in manifest.pages} == {1, 2, 3, 4}
    assert not any(WRONG_LAYER in row.raw_text for row in queue.entries)
    vault = build_vault(run, RenderOptions(page_fallback=True))
    assert validate_book(vault, run).ok
    corpus = project_corpus(run, run / "corpus", "local-only", language="en")
    return vault, corpus.out_dir


def _check_assets(vault: Path) -> None:
    figures = json.loads((vault / "metadata/figure_assets.json").read_text())["figures"]
    numbered = {item["number"]: item for item in figures if item["number"]}
    assert set(numbered) == {"1-1", "1-2", "1-3", "2-1", "3-1"}
    assert numbered["1-1"]["variant"] == "native-image"
    assert numbered["1-3"]["variant"] == "original"
    for number, truth in (("1-1", NATIVE_IMAGE), ("1-2", VECTOR), ("2-1", SCAN_FIGURE)):
        item = numbered[number]
        assert (vault / item["asset"]).is_file() and item["caption_block_id"]
        recorded = item["regions"][0]
        actual = Box(*(recorded[key] for key in ("x0", "y0", "x1", "y1")))
        assert intersection_over_union(actual, _asset_box(truth)) > 0.88
    rotated = [row for row in figures if row["pdf_page"] == 3]
    assert len(rotated) == 1
    region = rotated[0]["regions"][0]
    box = Box(*(region[key] for key in ("x0", "y0", "x1", "y1")))
    assert intersection_over_union(box, _asset_box((370, 135, 470, 265))) > 0.88
    notes = "\n".join(path.read_text() for path in (vault / "content").glob("*.md"))
    assert "^p0004" in notes and "#page=4" in notes
    assert "Rotated PDF caption control." in notes
    assert WRONG_LAYER not in notes and STALE_LAYER not in notes


def _check_offsets(vault: Path, corpus: Path) -> None:
    pages = set()
    for sidecar in corpus.glob("*.citations.json"):
        record = PdfCitations.model_validate_json(sidecar.read_text())
        text = document_path(corpus, record.doc_id).read_text()
        cursor = 0
        for page in record.pages:
            pages.add(page.page)
            assert page.char_start == cursor
            cursor = page.char_end
            for block in page.blocks:
                note = vault / str(block["vault_file"])
                assert f"^{block['vault_anchor']}" in note.read_text()
        assert cursor == len(text)
    assert pages == {1, 2, 3, 4}


def _published_bytes(root: Path) -> dict[str, bytes]:
    found = {}
    for path in root.rglob("*"):
        if not path.is_file() or path.is_symlink() or path.name == "processing_report.md":
            continue
        payload = path.read_bytes()
        if path.name == "render.json" or path.name.endswith(".metadata.json"):
            record = json.loads(payload)
            for field in ("run_dir", "capture_time", "acquisition_run_id"):
                record.pop(field, None)
            payload = json.dumps(record, sort_keys=True).encode()
        found[path.relative_to(root).as_posix()] = payload
    return found


def _asset_box(bounds: tuple[int, int, int, int]) -> Box:
    return Box(*(item * DPI / 72 for item in bounds))


def _recognize(
    image: np.ndarray,
    window: tuple[int, int, int, int],
    _language: str,
    _rotation: int,
    _scale: float,
) -> OcrPage:
    lines: list[Proposed] = []
    # The scanned strip and whole-page raster have different locations of surviving text.
    if image.shape == (1400, 1100) and window[1] > 200:
        lines.append(proposed(_asset_box((310, 153, 502, 167)), 0, RASTER_BODY))
    elif image.shape == (1400, 1100) and window[1] < 200:
        lines.append(
            proposed(_asset_box((70, 73, 304, 88)), 0, "A scanned page keeps its drawing.")
        )
        lines.append(proposed(_asset_box((106, 290, 266, 305)), 1, CAPTIONS[3]))
    return OcrPage(tuple((line,) for line in lines), tuple(lines))


class _Interrupt(HybridStage):
    def run(self, ctx: StageContext) -> StageResult:
        result = super().run(ctx)
        if ctx.pdf_page == 2:
            raise SimulatedKill()
        return result
