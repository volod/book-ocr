"""Local PDF evaluation worker, executed by the selected isolated Python."""

import json
import logging
import os
import re
import runpy
import sys
import time
from collections.abc import Callable
from functools import cache
from importlib.util import find_spec
from pathlib import Path
from typing import Any

_LOG = logging.getLogger(__name__)
_ENGLISH = "eng"
UNSTRUCTURED_DPI = 200
UNSTRUCTURED_MODEL = "yolox"
RAPID_MODEL_SIZE = "medium"

ReadPdf = Callable[[str], dict[str, Any]]

_OSD_PAGE = re.compile(r"^OSD failed \(doc .+, page: (\d+), OCR rectangle")
_TABLE_PAGE = re.compile(r"^Discarding the .+ on page (\d+) because .+decode limit")


class _DoclingFallbacks(logging.Handler):
    """Docling logs orientation and grid fallbacks that do not change conversion status."""

    def __init__(self) -> None:
        super().__init__(level=logging.WARNING)
        self.rows: list[dict[str, object]] = []

    def emit(self, record: logging.LogRecord) -> None:
        if not record.name.startswith("docling"):
            return
        message = record.getMessage()
        if match := _OSD_PAGE.match(message):
            self.rows.append({"page": int(match[1]) + 1, "kind": "ocr_without_osd"})
        elif match := _TABLE_PAGE.match(message):
            self.rows.append({"page": int(match[1]), "kind": "single_cell_table_decode_limit"})


@cache
def _baseline_api() -> dict[str, Any]:
    # The worker also runs with python -I, without the book-ocr package on sys.path.
    return runpy.run_path(str(Path(__file__).with_name("baseline_docling.py")))


def _docling(mode: str, artifacts: Path) -> ReadPdf:
    from docling.datamodel.pipeline_options import OcrMode, RapidOcrOptions, TesseractCliOcrOptions

    ocr = (
        TesseractCliOcrOptions(lang=[_ENGLISH], mode=OcrMode.FULL_PAGE)
        if mode == "tesseract"
        else RapidOcrOptions(
            lang=["iso:en"],
            backend="onnxruntime",
            model_size=RAPID_MODEL_SIZE,
            mode=OcrMode.FULL_PAGE if mode == "rapidocr" else OcrMode.PDF_AWARE_LAYOUT_REGIONS,
        )
    )
    converter, options = _baseline_api()["pdf_converter"](ocr, do_ocr=True)
    options.artifacts_path = artifacts
    settings = _docling_settings(options)

    def read(pdf: str) -> dict[str, Any]:
        result = converter.convert(pdf, raises_on_error=False)
        return {
            "status": result.status.value,
            "settings": settings,
            "errors": [error.model_dump(mode="json") for error in result.errors],
            "document": result.document.export_to_dict(),
        }

    return read


def _docling_settings(options: Any) -> dict[str, Any]:
    settings: dict[str, Any] = options.model_dump(mode="json", exclude={"artifacts_path"})
    settings["ocr_kind"] = options.ocr_options.kind if options.do_ocr else "disabled"
    settings["ocr_options"] = options.ocr_options.model_dump(mode="json")
    settings["layout_model"] = options.layout_options.model_spec.model_dump(mode="json")
    settings["table_structure_options"] = options.table_structure_options.model_dump(mode="json")
    return settings


def _unstructured(strategy: str) -> ReadPdf:
    os.environ["PDF_RENDER_DPI"] = str(UNSTRUCTURED_DPI)
    if cache_dir := os.environ.get("XDG_CACHE_HOME"):
        os.environ["MPLCONFIGDIR"] = str(Path(cache_dir) / "matplotlib")
    from unstructured.partition import pdf as partition

    if find_spec("en_core_web_sm") is None:
        raise RuntimeError("install the pinned spaCy English model with the survey environment")
    os.environ["OCR_AGENT"] = (
        "unstructured.partition.utils.ocr_models.tesseract_ocr.OCRAgentTesseract"
    )
    determine = partition.determine_pdf_or_image_strategy
    choices: list[str] = []

    def observe(*args: Any, **kwargs: Any) -> str:
        selected: str = determine(*args, **kwargs)
        choices.append(selected)
        return selected

    # Observe the library's actual dispatch in this isolated worker.
    partition.determine_pdf_or_image_strategy = observe

    def read(pdf: str) -> dict[str, Any]:
        choices.clear()
        elements = partition.partition_pdf(
            filename=pdf,
            strategy=strategy,
            languages=[_ENGLISH],
            infer_table_structure=strategy == "hi_res",
            hi_res_model_name=UNSTRUCTURED_MODEL,
            pdf_image_dpi=UNSTRUCTURED_DPI,
        )
        if len(choices) != 1:
            raise RuntimeError(f"unexpected strategy dispatches: {choices}")
        return {
            "status": "success" if choices[0] == strategy else "fallback",
            "settings": {
                "strategy": choices[0],
                "language": _ENGLISH,
                "backend": "tesseract",
                "layout": UNSTRUCTURED_MODEL if choices[0] == "hi_res" else None,
                "dpi": UNSTRUCTURED_DPI,
                "infer_table_structure": strategy == "hi_res",
            },
            "elements": [element.to_dict() for element in elements],
        }

    return read


def _markitdown() -> ReadPdf:
    from markitdown import MarkItDown

    converter = MarkItDown(enable_plugins=False)

    def read(pdf: str) -> dict[str, Any]:
        return {
            "status": "success",
            "settings": {"backend": "builtin-pdf", "plugins": False, "ocr": False},
            "text": converter.convert_local(pdf).text_content,
        }

    return read


def _baseline(pdf: str, force: bool) -> dict[str, Any]:
    attempts: list[dict[str, Any]] = []
    errors: list[dict[str, Any]] = []
    status = "failure"

    def observe(options: Any, result: Any, error: Exception | None) -> None:
        nonlocal status
        if error is not None:
            attempts.append({"ocr_kind": getattr(options, "kind", "default"), "error": str(error)})
            return
        attempts.append(_docling_settings(options))
        status = result.status.value
        errors.extend(item.model_dump(mode="json") for item in result.errors)

    try:
        pages = _baseline_api()["extract_pages"](
            Path(pdf), ocr_languages=(_ENGLISH,), force_ocr=force, observe=observe
        )
    except RuntimeError as exc:
        return {"status": "failure", "attempts": attempts, "errors": [str(exc)]}
    return {"status": status, "attempts": attempts, "errors": errors, "pages": pages}


def _reader(lane: str, artifacts: Path) -> ReadPdf:
    if lane.startswith("docling-"):
        return _docling(lane.removeprefix("docling-"), artifacts)
    if lane.startswith("unstructured-"):
        return _unstructured(lane.removeprefix("unstructured-"))
    if lane == "markitdown":
        return _markitdown()
    raise ValueError(f"unknown lane {lane!r}")


def main(lane: str, request: str) -> None:
    settings = json.loads(Path(request).read_text(encoding="ascii"))
    reader = None if lane == "baseline" else _reader(lane, Path(settings["docling_models"]))
    fallbacks = _DoclingFallbacks()
    root = logging.getLogger()
    root.addHandler(fallbacks)
    root.addHandler(logging.StreamHandler())
    for item in settings["inputs"]:
        fallbacks.rows.clear()
        start = time.monotonic()
        try:
            result = (
                reader(item["pdf"]) if reader is not None else _baseline(item["pdf"], item["force"])
            )
        except Exception as exc:
            _LOG.exception("converter failed on %s", item["id"])
            result = {"status": "failure", "errors": [f"{type(exc).__name__}: {exc}"]}
        result["seconds"] = round(time.monotonic() - start, 3)
        result["fallbacks"] = fallbacks.rows
        dest = Path(item["out"])
        temp = dest.with_suffix(".tmp")
        temp.write_text(json.dumps(result, ensure_ascii=True) + "\n", encoding="ascii")
        temp.replace(dest)


if __name__ == "__main__":
    main(*sys.argv[1:])
