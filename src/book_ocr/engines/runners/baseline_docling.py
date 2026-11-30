"""Shared Docling extraction, also executable in the isolated survey environment.

Keep imports here limited to the standard library and the isolated engine dependencies so
`python -I baseline_docling.py <pdf> <lang> <force> <out>` works without book-ocr installed.
"""

import json
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any

_EASY_LANG = {"eng": "en", "ukr": "uk", "en": "en", "uk": "uk"}
_DEFAULT_TESSERACT = ["ukr", "eng"]
_DEFAULT_EASY = ["uk", "en"]


def ocr_language_pairs(
    ocr_languages: tuple[str, ...] | None,
) -> tuple[list[str], list[str]]:
    """Tesseract tags and EasyOCR tags.

    ``None`` keeps the lane default, Ukrainian plus English. A book comparison passes the book's
    recorded language instead.
    """
    if ocr_languages is None:
        return list(_DEFAULT_TESSERACT), list(_DEFAULT_EASY)
    if not ocr_languages:
        raise ValueError("ocr language list is empty")
    tesseract = list(ocr_languages)
    easy = [_EASY_LANG.get(code, code) for code in ocr_languages]
    return tesseract, easy


def extract_pages(
    pdf_path: Path,
    *,
    ocr_languages: tuple[str, ...] | None,
    force_ocr: bool,
    observe: Callable[[Any, Any, Exception | None], None] | None = None,
) -> dict[int, str]:
    """Return raw Markdown for every 1-based PDF page."""
    last_error: Exception | None = None
    for ocr_options in _ocr_option_candidates(force_ocr, ocr_languages):
        try:
            converter, options = pdf_converter(ocr_options, do_ocr=force_ocr)
            result = converter.convert(str(pdf_path))
            pages = _pages(result.document)
        except Exception as exc:
            last_error = exc
            if observe is not None:
                observe(ocr_options, None, exc)
            continue
        if observe is not None:
            observe(options, result, None)
        return pages
    if last_error is not None:
        raise RuntimeError(f"docling failed for {pdf_path.name}: {last_error}") from last_error
    raise RuntimeError(f"docling failed for {pdf_path.name}: no OCR options available")


def pdf_converter(ocr_options: Any, *, do_ocr: bool) -> tuple[Any, Any]:
    """The baseline's layout and table settings, shared with explicit OCR experiments."""
    try:
        from docling.datamodel.base_models import InputFormat
        from docling.datamodel.pipeline_options import PdfPipelineOptions, TableStructureOptions
        from docling.document_converter import DocumentConverter, PdfFormatOption
    except ImportError as exc:
        raise RuntimeError("missing docling dependency") from exc
    options = PdfPipelineOptions()
    options.do_ocr = do_ocr
    options.do_table_structure = True
    options.table_structure_options = TableStructureOptions(do_cell_matching=True)
    _configure_accelerator(options)
    if do_ocr and ocr_options is not None:
        options.ocr_options = ocr_options
    converter = DocumentConverter(
        format_options={InputFormat.PDF: PdfFormatOption(pipeline_options=options)}
    )
    return converter, options


def _configure_accelerator(pipeline_options: Any) -> None:
    try:
        from docling.datamodel.accelerator_options import AcceleratorDevice, AcceleratorOptions
    except ImportError:
        return
    try:
        device = AcceleratorDevice.CUDA if _torch_cuda_available() else AcceleratorDevice.AUTO
        pipeline_options.accelerator_options = AcceleratorOptions(device=device)
    except Exception:
        return


def _torch_cuda_available() -> bool:
    try:
        import torch
    except ImportError:
        return False
    try:
        return bool(torch.cuda.is_available())
    except Exception:
        return False


def _ocr_option_candidates(
    force_full_page_ocr: bool, ocr_languages: tuple[str, ...] | None = None
) -> list[Any | None]:
    if not force_full_page_ocr:
        return [None]
    try:
        from docling.datamodel import pipeline_options as options
    except ImportError:
        return [None]
    tesseract, easy = ocr_language_pairs(ocr_languages)
    candidates = (
        (
            "TesseractCliOcrOptions",
            {"force_full_page_ocr": force_full_page_ocr, "lang": tesseract},
        ),
        ("RapidOcrOptions", {"force_full_page_ocr": force_full_page_ocr, "backend": "torch"}),
        (
            "EasyOcrOptions",
            {"force_full_page_ocr": force_full_page_ocr, "lang": easy, "use_gpu": True},
        ),
        ("OcrAutoOptions", {"force_full_page_ocr": force_full_page_ocr, "lang": easy}),
    )
    options_list: list[Any | None] = []
    for name, kwargs in candidates:
        cls = getattr(options, name, None)
        if cls is None:
            continue
        instance = _first_constructible(cls, kwargs, force_full_page_ocr)
        if instance is not None:
            options_list.append(instance)
    options_list.append(None)
    return options_list


def _first_constructible(cls: Any, kwargs: dict[str, Any], force_full_page_ocr: bool) -> Any:
    """Instantiate `cls` with progressively fewer kwargs (Docling versions differ)."""
    variants: tuple[dict[str, Any], ...] = (
        kwargs,
        {key: value for key, value in kwargs.items() if key != "backend"},
        {key: value for key, value in kwargs.items() if key not in {"backend", "lang"}},
        {"force_full_page_ocr": force_full_page_ocr},
        {},
    )
    for variant in variants:
        try:
            return cls(**variant)
        except Exception:
            continue
    return None


def _pages(document: Any) -> dict[int, str]:
    try:
        page_count = int(document.num_pages())
    except Exception:
        page_count = 0
    pages: dict[int, str] = {}
    for page_number in range(1, page_count + 1):
        pages[page_number] = _export_markdown(document, page_number)
    return pages


def _export_markdown(document: Any, page_number: int) -> str:
    kwargs: dict[str, Any] = {
        "compact_tables": True,
        "page_break_placeholder": None,
        "page_no": page_number,
    }
    try:
        return str(document.export_to_markdown(**kwargs))
    except TypeError:
        return str(document.export_to_markdown(page_no=page_number))


def main(pdf: str, language: str, force: str, dest: str) -> None:
    pages = extract_pages(Path(pdf), ocr_languages=(language,), force_ocr=force == "1")
    rows = [{"page": page, "text": text} for page, text in pages.items()]
    Path(dest).write_text(json.dumps(rows), encoding="utf-8")


if __name__ == "__main__":
    main(*sys.argv[1:])
