"""A copied whole-page reading must be the reading this stage's cache key names.

The implementation audit found that a recognition stage copied a sibling's saved reading
whenever the engine and variant matched. The copy sits outside the copying stage's key, so a
sibling read in another language, or a reading changed after its commit, reached the ledger
under a key that did not describe it.
"""

import json
from pathlib import Path

from book_ocr.contracts.run import BookStageSpec
from book_ocr.recovery.pipeline.config import RunRequest
from book_ocr.recovery.pipeline.runner import resume_run, start_run
from book_ocr.recovery.recognition.engines.protocol import EngineRead, EngineRequest, Proposed
from book_ocr.recovery.recognition.engines.registry import AdapterRegistry
from book_ocr.recovery.stages import StageRegistry
from book_ocr.recovery.stages.recognize import recognition_stages
from book_ocr.recovery.stages.render import RenderStage

_STAGES = ("layout", "ocr", "formula", "table")


class _Whole:
    """A whole-page engine whose text names the language it was asked for."""

    def __init__(self) -> None:
        self.calls: list[str] = []
        self.engine_id = "whole"
        self.stages = _STAGES
        self.shares_reading = True

    def available(self) -> None:
        return None

    def open(self) -> None:
        return None

    def close(self) -> None:
        return None

    def read(self, request: EngineRequest, stage: str) -> EngineRead:
        self.calls.append(stage)
        text = f"read in {request.language}"
        block = Proposed("body", 0, 10.0, 10.0, 80.0, 40.0, text, None)
        return EngineRead(self.engine_id, "script", request.variant, stage, (block,))


def _registry(engine: _Whole) -> StageRegistry:
    return StageRegistry((RenderStage(), *recognition_stages(AdapterRegistry((engine,)))))


def _texts(page: Path, stage: str) -> list[str]:
    reading = json.loads((page / stage / "reading.json").read_text(encoding="utf-8"))
    return [block["text"] for block in reading["blocks"]]


def test_a_sibling_read_in_another_language_is_read_again(scan_pdf: Path, out_root: Path) -> None:
    engine = _Whole()
    stages = (
        BookStageSpec(name="render"),
        BookStageSpec(name="layout", params={"engine": "whole", "ocr_language": "eng"}),
        BookStageSpec(name="ocr", params={"engine": "whole", "ocr_language": "deu"}),
    )
    outcome = start_run(
        RunRequest(source=scan_pdf, pages="1", batch_pages=1, stages=stages),
        out_root,
        _registry(engine),
    )
    page = outcome.run_dir / "pages" / "p0001"
    assert engine.calls == ["layout", "ocr"]
    assert _texts(page, "ocr") == ["read in deu"]
    assert "shared_from" not in (page / "ocr" / "stage.json").read_text(encoding="utf-8")


def test_a_sibling_reading_changed_after_commit_is_not_copied(
    scan_pdf: Path, out_root: Path
) -> None:
    engine = _Whole()
    stages = (
        BookStageSpec(name="render"),
        BookStageSpec(name="ocr", params={"engine": "whole", "ocr_language": "eng"}),
        BookStageSpec(name="layout", params={"engine": "whole", "ocr_language": "eng"}),
    )
    outcome = start_run(
        RunRequest(source=scan_pdf, pages="1", batch_pages=1, stages=stages),
        out_root,
        _registry(engine),
    )
    page = outcome.run_dir / "pages" / "p0001"
    assert engine.calls == ["ocr"]
    assert _texts(page, "layout") == ["read in eng"]
    # `ocr` runs again while its later sibling's committed file no longer matches its record.
    sibling = page / "layout" / "reading.json"
    sibling.write_text(sibling.read_text("utf-8").replace("read in eng", "read in xxx"), "utf-8")
    (page / "ocr" / "stage.json").unlink()
    resume_run(outcome.run_dir, registry=_registry(engine))
    assert engine.calls == ["ocr", "ocr"]
    assert _texts(page, "ocr") == ["read in eng"]
    assert _texts(page, "layout") == ["read in eng"]
