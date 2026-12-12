"""An upside-down page is read upright, and a PDF-reading engine reads the image it is mapped from.

MinerU and Docling open the one-page PDF, not the image. The PDF they receive must hold the
pixels the stage maps their boxes back from: the turned page, or the variant.
"""

from pathlib import Path

import numpy as np
import pymupdf

from book_ocr.contracts.run import BookStageSpec
from book_ocr.recovery.ledger.io import ledger_path, read_ledger
from book_ocr.recovery.pipeline.cache import read_record
from book_ocr.recovery.pipeline.config import RunRequest, read_config
from book_ocr.recovery.pipeline.runner import resume_run, start_run
from book_ocr.recovery.pipeline.source import stored_source_path
from book_ocr.recovery.recognition.engines.fake import FakeEngine
from book_ocr.recovery.recognition.engines.protocol import EngineRead, EngineRequest, Proposed
from book_ocr.recovery.recognition.engines.registry import AdapterRegistry
from book_ocr.recovery.stages import StageRegistry
from book_ocr.recovery.stages.preprocess import SignalsStage, VariantsStage
from book_ocr.recovery.stages.recognize import recognition_stages
from book_ocr.recovery.stages.render import RenderStage
from book_ocr.testing.pages import blob_box, clean_page, image_pdf, upside_down, with_blob

_MARK = (11, 13)


class _PdfReader(FakeEngine):
    """Reads only the PDF it is handed, as MinerU does, and reports where the mark is."""

    seen: list[tuple[str, tuple[int, int, int, int]]]

    def __init__(self) -> None:
        super().__init__()
        self.seen = []

    def read(self, request: EngineRequest, stage: str) -> EngineRead:
        with pymupdf.open(request.pdf) as document:
            pixmap = document[0].get_pixmap(colorspace=pymupdf.csGRAY)
            pixels = np.frombuffer(pixmap.samples, dtype=np.uint8)
            page = pixels.reshape(pixmap.height, pixmap.width)
        x0, y0, x1, y1 = blob_box(page)
        scale_x = request.width / pixmap.width
        scale_y = request.height / pixmap.height
        box = (x0 * scale_x, y0 * scale_y, x1 * scale_x, y1 * scale_y)
        self.seen.append((request.variant, (x0, y0, x1, y1)))
        block = Proposed("body", 0, *box, "MARK", None)
        return EngineRead(self.engine_id, None, request.variant, stage, (block,))


def _run(tmp_path: Path, ocr: dict[str, object], *, variants: bool) -> tuple[Path, _PdfReader]:
    scan = upside_down(with_blob(clean_page(), 0, 0, width=_MARK[0], height=_MARK[1]))
    library = tmp_path / "library"
    library.mkdir()
    source = image_pdf(library / "turned.pdf", scan)
    reader = _PdfReader()
    stages = [RenderStage(), SignalsStage()]
    specs = [BookStageSpec(name="render"), BookStageSpec(name="signals")]
    if variants:
        stages.append(VariantsStage())
        specs.append(BookStageSpec(name="variants"))
    registry = StageRegistry((*stages, *recognition_stages(AdapterRegistry((reader,)))))
    specs.extend((BookStageSpec(name="ocr", params=ocr), BookStageSpec(name="blocks")))
    result = start_run(
        RunRequest(source=source, pages="1", stages=tuple(specs)), tmp_path / "runs", registry
    )
    assert result.outcomes == {"ran": len(specs)}
    return result.run_dir, reader


def _region(run_dir: Path) -> tuple[float, float, float, float]:
    region = read_ledger(ledger_path(run_dir, "p0001")).blocks[0].region
    return (region.x0, region.y0, region.x1, region.y1)


def _corner() -> tuple[float, float, float, float]:
    height, width = clean_page().shape
    return (width - _MARK[0], height - _MARK[1], width, height)


def test_an_upside_down_page_is_read_upright_and_mapped_back_exactly(tmp_path: Path) -> None:
    run_dir, reader = _run(tmp_path, {"engine": "fake", "upright": True}, variants=False)
    assert reader.seen == [("original", (0, 0, *_MARK))]
    assert _region(run_dir) == _corner()
    record = (run_dir / "pages/p0001/ocr/stage.json").read_text(encoding="utf-8")
    assert '"upright_deg": 180' in record
    assert not (run_dir / "pages/p0001/ocr/upright.png").exists()


def test_a_pdf_engine_reads_the_variant_it_is_mapped_from(tmp_path: Path) -> None:
    run_dir, reader = _run(tmp_path, {"engine": "fake", "variant": "rotated"}, variants=True)
    assert reader.seen == [("rotated", (0, 0, *_MARK))]
    assert _region(run_dir) == _corner()


def test_without_upright_a_turned_page_is_read_as_scanned(tmp_path: Path) -> None:
    run_dir, reader = _run(tmp_path, {"engine": "fake"}, variants=False)
    height, width = clean_page().shape
    assert reader.seen == [("original", (width - _MARK[0], height - _MARK[1], width, height))]
    assert _region(run_dir) == _corner()


def test_a_moved_page_reuses_its_upright_reading_with_its_new_signal_digest(tmp_path: Path) -> None:
    original, reader = _run(tmp_path, {"engine": "fake", "upright": True}, variants=False)
    config = read_config(original)
    moved = tmp_path / "library" / "moved.pdf"
    with pymupdf.open(stored_source_path(original, config.source)) as source, pymupdf.open() as pdf:
        pdf.new_page()
        pdf.insert_pdf(source)
        pdf.save(moved)
    registry = StageRegistry(
        (RenderStage(), SignalsStage(), *recognition_stages(AdapterRegistry((reader,))))
    )
    reader.seen.clear()

    request = RunRequest(source=moved, pages="2", stages=tuple(config.stages), reuse_from=original)
    result = start_run(request, tmp_path / "runs", registry)

    assert not reader.seen
    first = read_record(original / "pages/p0001/ocr")
    reused = read_record(result.run_dir / "pages/p0002/ocr")
    assert first is not None and reused is not None
    assert reused.reused_from == str(original)
    assert reused.input_digests["render"] == first.input_digests["render"]
    assert reused.input_digests["signals"] != first.input_digests["signals"]
    assert reused.cache_key != first.cache_key
    assert resume_run(result.run_dir, registry=registry).outcomes == {"cached": len(config.stages)}

    as_scanned = tuple(
        spec.model_copy(update={"params": {"engine": "fake"}}) if spec.name == "ocr" else spec
        for spec in config.stages
    )
    result = start_run(
        RunRequest(source=moved, pages="2", stages=as_scanned, reuse_from=original),
        tmp_path / "runs",
        registry,
    )
    assert result.manifest.summary["ocr"]["reused"] == 0
    assert len(reader.seen) == 1
