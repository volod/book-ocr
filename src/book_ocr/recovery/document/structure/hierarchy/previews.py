"""Numbered lines that name a section without opening it.

A chapter opening prints an outline of its own sections under its title. An outline line is not
the section's heading when the contents puts that section on a later page, or when the same
number heads a later line of the chapter. Section lists stacked close on the page are already
contents (`section_lists`); this catches outlines spread over the opening's blocks.

A table can number its rows like sections of another chapter (a cost model's `7.1`-`7.3` inside
chapter 11). A section heading whose chapter number is lower than the chapter it falls in, and
whose title is not the contents title of that number, is such a row, and so are the subsections
under it. A section that repeats an earlier chapter's title, as a scan that repeats pages does,
stays a heading.
"""

from book_ocr.recovery.document.structure.constants import PAGE_TOLERANCE, TITLE_JACCARD
from book_ocr.recovery.document.structure.hierarchy.contents import Entry
from book_ocr.recovery.document.structure.hierarchy.headings import Heading
from book_ocr.recovery.document.structure.text import jaccard


def drop_previews(
    headings: list[Heading], entries: list[Entry], printed_of: dict[int, str | None]
) -> list[Heading]:
    """`headings` without chapter-opening outline lines and other chapters' table rows."""
    pages = {entry.number: entry.printed for entry in entries if entry.number}
    titles = {entry.number: entry.title for entry in entries if entry.number}
    outlines = _outline_lines(headings, pages, printed_of)
    kept = [item for index, item in enumerate(headings) if index not in outlines]
    return _without_foreign_rows(kept, titles)


def _outline_lines(
    headings: list[Heading], pages: dict[str, str], printed_of: dict[int, str | None]
) -> set[int]:
    found: set[int] = set()
    for index, chapter in enumerate(headings):
        if chapter.level == "chapter" and chapter.number:
            found |= _outline_of(headings, index, pages, printed_of)
    return found


def _outline_of(
    headings: list[Heading],
    index: int,
    pages: dict[str, str],
    printed_of: dict[int, str | None],
) -> set[int]:
    """Positions of the outline lines on the opening page of the chapter at `index`."""
    chapter = headings[index]
    span = _chapter_span(headings, index)
    found: set[int] = set()
    for position in span:
        item = headings[position]
        if item.pdf_page != chapter.pdf_page or not _of_chapter(item, chapter):
            continue
        later = any(headings[other].number == item.number for other in span if other > position)
        if later or _listed_later(item, pages, printed_of):
            found.add(position)
    return found


def _chapter_span(headings: list[Heading], index: int) -> list[int]:
    """Positions after a chapter heading up to the next chapter or part heading."""
    span: list[int] = []
    for position in range(index + 1, len(headings)):
        if headings[position].level in {"chapter", "part"}:
            break
        span.append(position)
    return span


def _of_chapter(item: Heading, chapter: Heading) -> bool:
    return item.number.casefold().startswith(f"{chapter.number.casefold()}.")


def _listed_later(item: Heading, pages: dict[str, str], printed_of: dict[int, str | None]) -> bool:
    """The contents puts this section on a later page than the chapter opening it is read on."""
    listed = pages.get(item.number, "")
    printed = printed_of.get(item.pdf_page) or ""
    if not (listed.isdigit() and printed.isdigit()):
        return False
    return int(listed) - int(printed) > PAGE_TOLERANCE


def _without_foreign_rows(headings: list[Heading], titles: dict[str, str]) -> list[Heading]:
    kept: list[Heading] = []
    current: int | None = None
    accepted: set[str] = set()
    for item in headings:
        if item.level in {"chapter", "part"} and item.number:
            current = int(item.number) if item.number.isdigit() else None
            accepted = set()
            kept.append(item)
            continue
        head, dot, _rest = item.number.partition(".")
        if current is None or not dot or not head.isdigit() or int(head) >= current:
            kept.append(item)
            continue
        section = ".".join(item.number.split(".")[:2])
        if item.level == "section" and jaccard(item.title, titles.get(item.number, "")) >= (
            TITLE_JACCARD
        ):
            accepted.add(section)
            kept.append(item)
        elif item.level == "subsection" and section in accepted:
            kept.append(item)
    return kept
