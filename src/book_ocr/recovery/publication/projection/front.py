"""The YAML front matter that opens a corpus document with its extended name.

The front matter is the leading part of the first page span and carries no block. Every other
offset moves by its length, so the text and offsets after `text_start` are those of the document
without front matter, and the page spans still partition the whole text.
"""

import re

from book_ocr.contracts.base import JsonObject
from book_ocr.recovery.publication.projection.spans import PageSpan, RenderedDocument
from book_ocr.recovery.publication.vault.notes.properties import yaml_text

_NOT_NEWLINE = re.compile(r"[^\n]")
_OFFSET_FIELDS = ("char_start", "char_end")


def front_matter(title: str) -> str:
    """`---`, the title as a YAML double-quoted scalar, `---`, and a blank line."""
    return f"---\ntitle: {yaml_text(title)}\n---\n\n"


def with_front_matter(document: RenderedDocument, title: str) -> tuple[RenderedDocument, int]:
    """The document opened by its front matter, and the offset its recovered text starts at."""
    front = front_matter(title)
    shift = len(front)
    pages = [_shift_page(page, shift) for page in document.pages]
    if pages:
        first = pages[0]
        pages[0] = PageSpan(first.page, 0, first.char_end, first.blocks)
    return RenderedDocument(front + document.text, tuple(pages)), shift


def blank_front(text: str, text_start: int) -> str:
    """The text with its front matter blanked to spaces, so a scanner reads only recovered
    text at unchanged offsets and on unchanged lines."""
    return _NOT_NEWLINE.sub(" ", text[:text_start]) + text[text_start:]


def _shift_page(page: PageSpan, shift: int) -> PageSpan:
    blocks = tuple(_shift_block(block, shift) for block in page.blocks)
    return PageSpan(page.page, page.char_start + shift, page.char_end + shift, blocks)


def _shift_block(block: JsonObject, shift: int) -> JsonObject:
    moved = _shifted(block, shift)
    markers = block.get("markers")
    if isinstance(markers, list):
        moved["markers"] = [
            _shifted(marker, shift) if isinstance(marker, dict) else marker for marker in markers
        ]
    return moved


def _shifted(row: JsonObject, shift: int) -> JsonObject:
    moved = dict(row)
    for name in _OFFSET_FIELDS:
        value = moved.get(name)
        if isinstance(value, int):
            moved[name] = value + shift
    return moved
