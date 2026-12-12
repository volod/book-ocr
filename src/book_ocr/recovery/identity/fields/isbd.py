"""Structured bibliographic records: a CIP block or an ISBD-style description.

Both write the title area as `Title : other title / statement of responsibility`, and an
ISBD description continues with areas separated by `. -- ` (a period, a dash, a space):
edition, then `Place : Publisher, Year`. The separators are the same in every language, so
the record is parsed by punctuation alone. A Ukrainian or Russian description may open with
its main heading, `Family I. I.`, before the title. A block without areas whose title part
holds a sentence break is prose that happens to hold a slash, not a record.
"""

import re
from dataclasses import dataclass

from book_ocr.recovery.identity.fields.dates import edition_number, plausible_year
from book_ocr.recovery.identity.fields.pages import FieldPage
from book_ocr.recovery.publication.vault.types import RenderBlock

_AREA = re.compile(r"\.\s+[-\u2013\u2014]{1,2}\s+")
_HEADING = re.compile(r"^([^\W\d_][\w'-]+)\s+((?:\w{1,2}\.\s?){1,3})\s*(?=\S)")
_PUBLICATION = re.compile(r":\s*([^,:;]+?)\s*,\s*(?:[^\d]{0,12})?((?:1[4-9]|20)\d\d)\b")
# A sentence break before the slash: a CIP title area has none, a biography line does.
_SENTENCE = re.compile(r"\.\s")
MAX_TITLE_CHARS = 300


@dataclass(frozen=True, slots=True)
class StructuredRecord:
    """What one structured record states, and where it was read."""

    page: FieldPage
    block: RenderBlock
    title: str
    subtitle: str
    responsibility: str
    heading: str
    edition: int | None
    edition_text: str
    publisher: str
    year: int | None


def find_records(pages: list[FieldPage]) -> list[StructuredRecord]:
    """Every structured record on the pages, in PDF and reading order."""
    found: list[StructuredRecord] = []
    for page in pages:
        for block in page.blocks:
            record = parse_record(page, block)
            if record is not None:
                found.append(record)
    return found


def parse_record(page: FieldPage, block: RenderBlock) -> StructuredRecord | None:
    """The record a block states, or None when it has no title area."""
    text = " ".join(block.text.split())
    if " / " not in text:
        return None
    areas = _AREA.split(text)
    title_area, responsibility = areas[0].split(" / ", 1)
    heading = ""
    match = _HEADING.match(title_area)
    if match is not None and len(areas) > 1:
        heading = f"{match.group(1)} {match.group(2).strip()}"
        title_area = title_area[match.end() :]
    if len(areas) == 1 and (_SENTENCE.search(title_area) or responsibility.endswith("/")):
        return None  # prose with a slash, such as a contributor's biography
    title, _, subtitle = (part.strip(" .") for part in title_area.partition(" : "))
    if not title or len(title) > MAX_TITLE_CHARS:
        return None
    edition, edition_text = _edition(areas[1:])
    publisher, year = _publication(areas[1:])
    return StructuredRecord(
        page=page,
        block=block,
        title=title,
        subtitle=subtitle,
        responsibility=responsibility.strip(" ."),
        heading=heading,
        edition=edition,
        edition_text=edition_text,
        publisher=publisher,
        year=year,
    )


def _edition(areas: list[str]) -> tuple[int | None, str]:
    for area in areas:
        number = edition_number(area)
        if number is not None:
            return number, area.strip(" .")
    return None, ""


def _publication(areas: list[str]) -> tuple[str, int | None]:
    for area in areas:
        match = _PUBLICATION.search(area)
        if match is not None and plausible_year(int(match.group(2))):
            return match.group(1).strip(), int(match.group(2))
    return "", None
