"""The in-process Docling baseline with the same PDF diagnostics and cleanup as the isolated lane."""

from pathlib import Path

from book_ocr.recovery.recognition.engines.runners import baseline_docling
from book_ocr.support.pdf import clean_pdf_text, inspect_pdf, is_image_only_pdf


def extract_pages(
    pdf_path: Path,
    *,
    ocr_languages: tuple[str, ...] | None = None,
    force_ocr: bool | None = None,
) -> dict[int, str]:
    """Return cleaned Markdown keyed by PDF page, omitting empty pages."""
    if force_ocr is None:
        force_ocr = is_image_only_pdf(inspect_pdf(pdf_path))
    pages = baseline_docling.extract_pages(
        pdf_path, ocr_languages=ocr_languages, force_ocr=force_ocr
    )
    return {page: text for page, raw in pages.items() if (text := clean_pdf_text(raw))}
