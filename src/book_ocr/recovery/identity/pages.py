"""The reliable words of a recovered result, page by page.

Only the book's own prose counts: body, heading, caption, and footnote blocks. Page furniture,
formulas, tables, and figures stay out, and so does every span an open review mark covers,
whatever its reason. A failed page has no reliable words. A page the scan holds twice counts
once, at its first copy, so a repeated page leaves the text key unchanged.
"""

from collections.abc import Iterable

from book_ocr.recovery.identity.constants import CONTENT_KINDS, HEADING_CHARS
from book_ocr.recovery.identity.textkey import PageWords
from book_ocr.recovery.identity.words import words
from book_ocr.recovery.publication.vault.defects.scan_defects import scan_defects
from book_ocr.recovery.publication.vault.types import BookLoad, RenderBlock


def repeated_pages(loaded: BookLoad) -> dict[int, int]:
    """Each second copy's PDF page and the first copy it repeats."""
    return {
        row.pdf_page: row.other_pdf_page
        for row in scan_defects(loaded)
        if row.kind == "duplicate" and row.other_pdf_page is not None
    }


def reliable_pages(loaded: BookLoad, repeats: dict[int, int]) -> list[PageWords]:
    """The reliable words of every page the scan holds once, in PDF order."""
    by_page: dict[int, list[str]] = {}
    for block in loaded.blocks:
        if block.pdf_page in repeats or not _content(block):
            continue
        by_page.setdefault(block.pdf_page, []).extend(words(unmarked_text(block)))
    return [PageWords(page, tuple(found)) for page, found in sorted(by_page.items()) if found]


def unmarked_text(block: RenderBlock) -> str:
    """The block's resolved text without the spans its review marks cover."""
    text = block.text
    cuts = sorted((max(0, mark.start), min(len(text), mark.end)) for mark in block.marks)
    kept: list[str] = []
    cursor = 0
    for start, end in cuts:
        if start > cursor:
            kept.append(text[cursor:start])
        cursor = max(cursor, end)
    kept.append(text[cursor:])
    return " ".join(kept)


def first_heading(blocks: Iterable[RenderBlock], contents: Iterable[int] = ()) -> str:
    """The first heading's reliable text outside the contents pages, shortened at a word
    boundary."""
    skipped = set(contents)
    for block in blocks:
        if block.kind != "heading" or block.pdf_page in skipped or not _content(block):
            continue
        text = " ".join(unmarked_text(block).split())
        if text:
            return _shorten(text)
    return ""


def _content(block: RenderBlock) -> bool:
    return (
        block.kind in CONTENT_KINDS
        and not block.failed
        and block.resolved is not None
        and bool(block.text)
    )


def _shorten(text: str) -> str:
    if len(text) <= HEADING_CHARS:
        return text
    cut = text[:HEADING_CHARS].rsplit(" ", 1)[0]
    return cut or text[:HEADING_CHARS]
