"""Automatic native, raster, and regional recognition through the normal run stages."""

from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

import cv2
import pymupdf

from book_ocr.contracts.run import PageInventoryRecord
from book_ocr.recovery.pipeline.cache import read_record
from book_ocr.recovery.preprocess.images import read_pixels
from book_ocr.recovery.recognition.hybrid import HYBRID_STAGE
from book_ocr.recovery.recognition.hybrid.ocr import DEFAULT_LANGUAGE, LANGUAGE, engine_identity
from book_ocr.recovery.recognition.hybrid.recover import Recovery, recover
from book_ocr.recovery.stages import StageContext, StageResult
from book_ocr.recovery.stages.render import PAGE_IMAGE_FILENAME, RENDER_STAGE

_POINTS_PER_INCH = 72


class HybridStage:
    name = HYBRID_STAGE
    version = "5"
    inputs: tuple[str, ...] = (RENDER_STAGE,)
    reads_source = True
    model_required = False

    def tool_identity(self) -> str:
        return f"pymupdf {pymupdf.VersionBind}; opencv {cv2.__version__}; tesseract"

    def validate_params(self, params: Mapping[str, Any]) -> list[str]:
        errors = [f"hybrid: unknown parameter {key!r}" for key in params if key != "ocr_language"]
        language = params.get("ocr_language", DEFAULT_LANGUAGE)
        if not isinstance(language, str) or LANGUAGE.fullmatch(language) is None:
            errors.append("hybrid: ocr_language must be one or more Tesseract codes joined by '+'")
        return errors

    def effective_params(
        self,
        params: Mapping[str, Any],
        inventory: PageInventoryRecord,
        document: pymupdf.Document,
        pdf_page: int,
    ) -> dict[str, Any]:
        language = str(params.get("ocr_language", DEFAULT_LANGUAGE))
        return {"ocr_language": language, "ocr_engine": engine_identity(language)}

    def page_params(
        self,
        params: Mapping[str, Any],
        inputs: Mapping[str, Path],
        inventory: PageInventoryRecord,
        document: pymupdf.Document,
        pdf_page: int,
    ) -> dict[str, Any]:
        record = read_record(inputs[RENDER_STAGE])
        if record is None:
            raise ValueError("hybrid requires a committed render record")
        return {
            **self.effective_params(params, inventory, document, pdf_page),
            "dpi": record.meta["dpi"],
        }

    def validate_configured(self, configured_before: Sequence[str]) -> list[str]:
        from book_ocr.recovery.stages.recognize import RECOGNITION_STAGES

        if any(stage in configured_before for stage in RECOGNITION_STAGES):
            return ["hybrid supplies its own recognition; remove the preceding recognition stages"]
        return []

    def run(self, ctx: StageContext) -> StageResult:
        render = read_pixels(ctx.inputs[RENDER_STAGE] / PAGE_IMAGE_FILENAME)
        result = recover(
            ctx.document[ctx.pdf_page - 1],
            render,
            int(ctx.params["dpi"]) / _POINTS_PER_INCH,
            str(ctx.params["ocr_language"]),
            str(ctx.params["ocr_engine"]),
            ctx.work_dir,
        )
        return StageResult(meta=_summary(result))


def _summary(result: Recovery) -> dict[str, Any]:
    counts = {name: len(read.blocks) for name, read in result.reads.items()}
    route = _route(bool(counts["native"]), result.window is not None, bool(counts["visuals"]))
    return {
        "route": route,
        "ocr_window": list(result.window or ()),
        "ocr_error": result.error,
        "native_assets": result.native_assets,
        **counts,
    }


def _route(native: bool, ocr: bool, visuals: bool) -> str:
    if native:
        return "mixed" if ocr else "native"
    if ocr:
        return "ocr"
    return "visual" if visuals else "blank"
