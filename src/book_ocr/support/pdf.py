"""PDF diagnostics and page copying shared by recovery, scoring, and the survey."""

import re
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from pymupdf import Document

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
        import pymupdf
    except ImportError as exc:
        return PdfDiagnostics(error=f"missing PyMuPDF dependency: {exc}")
    try:
        doc = pymupdf.open(pdf_path)
    except Exception as exc:
        return PdfDiagnostics(error=f"PyMuPDF could not open PDF: {type(exc).__name__}: {exc}")

    with doc:
        if doc.needs_pass:
            return PdfDiagnostics(
                page_count=doc.page_count, encrypted=bool(doc.is_encrypted), needs_password=True
            )
        embedded_text_chars = 0
        image_pages = 0
        image_only_pages = 0
        for page in doc.pages():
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
            needs_password=False,
            embedded_text_chars=embedded_text_chars,
            image_pages=image_pages,
            image_only_pages=image_only_pages,
        )


def write_image_pdf(image: Path, dest: Path, width_pt: float, height_pt: float) -> None:
    """A one-page PDF whose page is `image`, at the given size in points."""
    import pymupdf

    with pymupdf.open() as output:
        page = output.new_page(width=width_pt, height=height_pt)
        page.insert_image(page.rect, filename=str(image))
        output.save(dest, garbage=3, deflate=True, no_new_id=True)


def write_pdf_pages(
    source: "Document",
    pages: Iterable[int],
    dest: Path,
    *,
    compress: bool = False,
    stable_id: bool = False,
) -> None:
    """Copy one-based pages from an open document in the supplied order."""
    import pymupdf

    with pymupdf.open() as output:
        for page in pages:
            output.insert_pdf(source, from_page=page - 1, to_page=page - 1)
        output.save(dest, garbage=3 if compress else 0, deflate=compress, no_new_id=stable_id)
