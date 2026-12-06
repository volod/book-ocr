"""A reused ledger keeps the page it was built for.

Two identical rasters share a recognition cache key. The ledger names the page in its block ids,
so copying one page's ledger onto the other would attach those ids to the wrong page.
"""

from pathlib import Path

from book_ocr.contracts.run import BookStageSpec
from book_ocr.recovery.ledger.io import read_ledger
from book_ocr.recovery.pipeline.config import RunRequest
from book_ocr.recovery.pipeline.runner import start_run
from book_ocr.recovery.recognition.engines.fake import FakeEngine
from book_ocr.recovery.recognition.engines.registry import AdapterRegistry
from book_ocr.recovery.stages import StageRegistry
from book_ocr.recovery.stages.recognize import recognition_stages
from book_ocr.recovery.stages.render import RenderStage
from book_ocr.testing.scan import make_duplicate_scan


def test_reuse_keeps_each_duplicate_page_its_own_block_ids(tmp_path: Path) -> None:
    library = tmp_path / "library"
    library.mkdir()
    scan = make_duplicate_scan(library / "scan.pdf")
    stages = (
        BookStageSpec(name="render"),
        BookStageSpec(name="ocr", params={"engine": "fake"}),
        BookStageSpec(name="blocks"),
    )
    registry = StageRegistry((RenderStage(), *recognition_stages(AdapterRegistry((FakeEngine(),)))))
    out = tmp_path / "runs"
    first = start_run(
        RunRequest(source=scan, pages="1-2", batch_pages=2, stages=stages), out, registry
    )
    second = start_run(
        RunRequest(
            source=scan, pages="1-2", batch_pages=2, stages=stages, reuse_from=first.run_dir
        ),
        out,
        registry,
    )
    readings = []
    for page_id, pdf_page in (("p0001", 1), ("p0002", 2)):
        ledger = read_ledger(second.run_dir / "pages" / page_id / "blocks.json")
        assert ledger.page_id == page_id
        assert ledger.pdf_page == pdf_page
        assert ledger.blocks
        assert all(block.block_id.startswith(f"{page_id}-") for block in ledger.blocks)
        readings.append([reading.text for block in ledger.blocks for reading in block.readings])
    assert readings[0] == readings[1]
