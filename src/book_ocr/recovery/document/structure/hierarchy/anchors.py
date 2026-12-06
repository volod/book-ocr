"""Headings a contents entry finds on its printed page when heading recognition missed them.

A chapter opening is often read as one block: the number and title, the byline, and the
chapter's outline. That block is too long to be a heading line, so recognition skips it, and the
chapter's text falls under the part before it. The contents names the chapter and its printed
page, so the first printed line of a block on that page that opens with the chapter's number is
its heading. A section entry is found the same way anywhere on its page. A chapter the contents
lost to OCR is implied by its sections' entries and looked for just before the first of them.

An anchor needs both the number read on the page and the page the contents gives. A contents
entry with no such line stays a `contents-without-heading` conflict.
"""

from dataclasses import dataclass

from book_ocr.recovery.document.structure.constants import (
    ANCHOR_CHAPTER_MAX_Y,
    ANCHOR_IMPLIED_BACK,
    PAGE_TOLERANCE,
)
from book_ocr.recovery.document.structure.hierarchy.contents import Entry
from book_ocr.recovery.document.structure.hierarchy.headings import Heading, is_body
from book_ocr.recovery.document.structure.lines import Line
from book_ocr.recovery.document.structure.text import clean_title, norm_space, split_heading

# A chapter number is an integer or an appendix letter; a section number has a point.
_CHAPTER_LEVELS = frozenset({"chapter"})


@dataclass(frozen=True)
class _Want:
    """One heading the contents promises: its number, title, and where to look."""

    level: str
    number: str
    title: str
    printed: list[str]


def anchor_headings(
    grouped: list[tuple[int, list[Line]]],
    headings: list[Heading],
    entries: list[Entry],
    printed_of: dict[int, str | None],
    furniture_ids: set[str],
) -> list[Heading]:
    """`headings` with a heading added for each contents entry found on its printed page."""
    seen = {_key(item.level, item.number) for item in headings if item.number}
    wants = [want for want in _wants(entries) if _key(want.level, want.number) not in seen]
    if not wants:
        return headings
    pages = {pdf: lines for pdf, lines in grouped}
    by_printed = _pdf_pages(printed_of)
    found: list[Heading] = []
    for want in wants:
        heading = _find(want, pages, by_printed, furniture_ids)
        if heading is not None:
            found.append(heading)
            seen.add(_key(want.level, want.number))
    return _in_order(grouped, [*headings, *found])


def _wants(entries: list[Entry]) -> list[_Want]:
    """Contents chapters and sections with a printed arabic page, and chapters their sections
    imply when the contents line of the chapter itself was not read."""
    wants: list[_Want] = []
    chapters = {entry.number.casefold() for entry in entries if entry.level == "chapter"}
    implied: set[str] = set()
    for entry in entries:
        if not entry.number or not entry.printed.isdigit():
            continue
        if entry.level in {"chapter", "section"}:
            wants.append(_Want(entry.level, entry.number, entry.title, _around(entry.printed)))
        chapter = entry.number.split(".")[0]
        if entry.level == "section" and chapter.casefold() not in chapters | implied:
            implied.add(chapter.casefold())
            wants.append(_Want("chapter", chapter, "", _before(entry.printed)))
    return wants


def _around(printed: str) -> list[str]:
    """The printed page first, then its neighbours within the contents tolerance."""
    value = int(printed)
    near = [str(value + step) for step in range(-PAGE_TOLERANCE, PAGE_TOLERANCE + 1) if step]
    return [printed, *near]


def _before(printed: str) -> list[str]:
    """A chapter opens on its first section's page or a page or two before it."""
    value = int(printed)
    return [str(value - step) for step in range(ANCHOR_IMPLIED_BACK + 1) if value - step > 0]


def _pdf_pages(printed_of: dict[int, str | None]) -> dict[str, list[int]]:
    found: dict[str, list[int]] = {}
    for pdf in sorted(printed_of):
        printed = printed_of[pdf]
        if printed:
            found.setdefault(printed, []).append(pdf)
    return found


def _find(
    want: _Want,
    pages: dict[int, list[Line]],
    by_printed: dict[str, list[int]],
    furniture_ids: set[str],
) -> Heading | None:
    for printed in want.printed:
        for pdf in by_printed.get(printed, []):
            line = _line_on(want, pages.get(pdf, []), furniture_ids)
            if line is not None:
                return _heading(want, line)
    return None


def _line_on(want: _Want, lines: list[Line], furniture_ids: set[str]) -> Line | None:
    """The line on this page that opens with the wanted number, if one does.

    A chapter opening lists its own sections above the first one's heading, so for a section
    the last such line on the page is the heading.
    """
    matches = [line for line in lines if is_body(line, furniture_ids) and _opens(want, line)]
    if not matches:
        return None
    return matches[0] if want.level in _CHAPTER_LEVELS else matches[-1]


def _opens(want: _Want, line: Line) -> bool:
    """The block's first printed line starts with the wanted number."""
    if want.level in _CHAPTER_LEVELS and line.y_frac > ANCHOR_CHAPTER_MAX_Y:
        return False
    first = _first_line(line)
    if want.level in _CHAPTER_LEVELS and first.casefold() == want.number.casefold():
        return True
    parts = split_heading(first)
    if parts is None or not parts.title or parts.number.casefold() != want.number.casefold():
        return False
    return parts.level == want.level


def _heading(want: _Want, line: Line) -> Heading:
    title = want.title or _observed_title(line) or f"Chapter {want.number}"
    return Heading(want.level, want.number, title, line.pdf_page, line.block_id, "numbered-heading")


def _observed_title(line: Line) -> str:
    """The title the page prints after the number, or on the next line under a bare number."""
    rows = _rows(line)
    parts = split_heading(rows[0]) if rows else None
    if parts is not None and parts.title and not parts.title.startswith("Chapter "):
        return parts.title
    return clean_title(rows[1]) if len(rows) > 1 else ""


def _first_line(line: Line) -> str:
    rows = _rows(line)
    return rows[0] if rows else ""


def _rows(line: Line) -> list[str]:
    return [norm_space(row) for row in (line.raw or line.text).split("\n") if row.strip()]


def _key(level: str, number: str) -> tuple[str, str]:
    return (level, number.casefold())


def _in_order(grouped: list[tuple[int, list[Line]]], headings: list[Heading]) -> list[Heading]:
    """Headings in reading order: by page, then by their block's place in the page's lines."""
    rank: dict[str, tuple[int, int]] = {}
    for page_index, (_pdf, lines) in enumerate(grouped):
        for line_index, line in enumerate(lines):
            rank.setdefault(line.block_id, (page_index, line_index))
    return sorted(headings, key=lambda item: rank.get(item.block_id, (len(grouped), 0)))
