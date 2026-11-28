"""Cheap PDF diagnostics: page count, encryption, and whether any page carries a text layer.

These explain why a source is refused or why a baseline lane forces OCR; they never extract
content. PyMuPDF is a required dependency, but a missing or unreadable file is reported in the
diagnostics rather than raised, so an inventory can name the problem.
"""

import re
from dataclasses import dataclass
from pathlib import Path

_MANY_BLANK_LINES = re.compile(r"\n{3,}")


@dataclass(frozen=True)
class PdfDiagnostics:
    """PDF-level diagnostics used to explain a refused or image-only source."""

    page_count: int | None = None
    encrypted: bool | None = None
    needs_password: bool | None = None
    embedded_text_chars: int | None = None
    image_pages: int | None = None
    image_only_pages: int | None = None
    error: str | None = None


def clean_pdf_text(text: str) -> str:
    """Normalize extracted text: form feeds to paragraph breaks, no trailing or repeated blanks."""
    text = text.replace("\x0c", "\n\n")
    lines = [line.rstrip() for line in text.splitlines()]
    return _MANY_BLANK_LINES.sub("\n\n", "\n".join(lines)).strip()


def is_image_only_pdf(diagnostics: PdfDiagnostics) -> bool:
    """Whether every page is an image with no embedded text at all."""
    return bool(
        diagnostics.page_count
        and diagnostics.image_only_pages == diagnostics.page_count
        and diagnostics.embedded_text_chars == 0
    )


def inspect_pdf(pdf_path: Path) -> PdfDiagnostics:
    """Collect cheap diagnostics that explain parser failures and short extractions."""
    try:
        import fitz
    except ImportError as exc:
        return PdfDiagnostics(error=f"missing PyMuPDF dependency: {exc}")
    try:
        doc = fitz.open(pdf_path)
    except Exception as exc:
        return PdfDiagnostics(error=f"PyMuPDF could not open PDF: {type(exc).__name__}: {exc}")

    embedded_text_chars = 0
    image_pages = 0
    image_only_pages = 0
    for page in doc:
        text_chars = len((page.get_text("text") or "").strip())
        images = len(page.get_images(full=True))
        embedded_text_chars += text_chars
        if images:
            image_pages += 1
        if images and text_chars == 0:
            image_only_pages += 1
    return PdfDiagnostics(
        page_count=doc.page_count,
        encrypted=bool(doc.is_encrypted),
        needs_password=bool(doc.needs_pass),
        embedded_text_chars=embedded_text_chars,
        image_pages=image_pages,
        image_only_pages=image_only_pages,
    )
