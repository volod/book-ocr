"""Page-number and running-header lines, found from where they sit and what repeats.

The block kind is not read. A page number is a short numeral in the outer margin of the
band where such numerals repeat. A running header is the other short text in the top band.
Each band follows the page's own text block, so a scan that sits lower on one page than on
another still has its furniture read.
"""

import re
from collections import defaultdict
from dataclasses import dataclass, replace

from book_ocr.contracts.structure import RunningHeader
from book_ocr.recovery.document.structure.constants import (
    CENTER_HIGH,
    CENTER_LOW,
    FOLIO_DEPTH,
    FOOTER_BAND,
    FURNITURE_LIMIT,
    HEADER_BAND,
    HEADER_DEPTH,
    HEADER_MAX_CHARS,
    HEADER_MAX_WORDS,
    HEADER_MIN_PAGES,
    HEADER_REPEAT,
    NARROW_WIDTH,
    OUTER_MARGIN,
    PAGE_NUMBER_BAND,
)
from book_ocr.recovery.document.structure.folios.folio_chain import Observation, folio_chain
from book_ocr.recovery.document.structure.hierarchy.headings import standalone_section_title
from book_ocr.recovery.document.structure.lines import Line
from book_ocr.recovery.document.structure.text import (
    header_key,
    norm_space,
    roman_value,
    split_heading,
)

_CONTENTS_TITLE = re.compile(r"^(?:table\s+of\s+)?contents$", re.IGNORECASE)
_LEADERS = re.compile(r"\.{2,}|…")


@dataclass(frozen=True)
class PageHit:
    """One numeral that sits where a printed page number sits."""

    pdf: int
    value: int
    scheme: str
    block_id: str
    # Inside the fixed band, not only the band widened to follow the page's text.
    firm: bool = True


@dataclass(frozen=True)
class _Extent:
    """Where a page's text starts and ends, as fractions of its height."""

    top: float
    bottom: float


def page_hits(lines: list[Line]) -> list[PageHit]:
    """The page-number candidates of the band (top or foot) whose numerals form a longer series."""
    extents = _extents(lines)
    header: list[PageHit] = []
    footer: list[PageHit] = []
    openings: list[PageHit] = []
    for line in lines:
        hit = _hit(line)
        if hit is None:
            continue
        extent = extents[line.pdf_page]
        if line.y_frac <= _top_limit(extent, PAGE_NUMBER_BAND, FOLIO_DEPTH) and _outer(line):
            header.append(replace(hit, firm=line.y_frac <= PAGE_NUMBER_BAND))
        elif line.y_frac >= _foot_limit(extent) and (_outer(line) or _centered(line)):
            footer.append(replace(hit, firm=line.y_frac >= FOOTER_BAND))
            if hit.scheme == "arabic" and hit.value == 1 and _centered(line):
                openings.append(footer[-1])
    if _series_length(footer) > _series_length(header):
        return footer
    if openings:
        return _with_opening(header, openings)
    return header


def _with_opening(header: list[PageHit], openings: list[PageHit]) -> list[PageHit]:
    """A chapter opener may move printed 1 to the foot before running headers start."""
    chain = folio_chain([observation(hit) for hit in header if hit.scheme == "arabic"])
    if len(chain) < 2:
        return header
    first, second = chain[:2]
    if (first.value, second.value) != (2, 3) or second.pdf != first.pdf + 1:
        return header
    pdf = first.pdf - 1
    candidates = [hit for hit in openings if hit.pdf == pdf]
    if len(candidates) != 1 or any(hit.pdf == pdf for hit in header):
        return header
    return sorted(header + candidates, key=lambda hit: hit.pdf)


def _extents(lines: list[Line]) -> dict[int, _Extent]:
    tops: dict[int, float] = {}
    bottoms: dict[int, float] = {}
    for line in lines:
        if not line.text.strip():
            continue
        tops[line.pdf_page] = min(tops.get(line.pdf_page, 1.0), line.y_frac)
        bottoms[line.pdf_page] = max(bottoms.get(line.pdf_page, 0.0), line.y_frac)
    pages = {line.pdf_page for line in lines}
    return {pdf: _Extent(tops.get(pdf, 0.0), bottoms.get(pdf, 1.0)) for pdf in pages}


def _top_limit(extent: _Extent, fixed: float, depth: float) -> float:
    """The fixed band, widened to follow a page whose text starts lower on the scan."""
    return max(fixed, min(extent.top + depth, FURNITURE_LIMIT))


def _foot_limit(extent: _Extent) -> float:
    return min(FOOTER_BAND, max(extent.bottom - FOLIO_DEPTH, 1 - FURNITURE_LIMIT))


def _series_length(hits: list[PageHit]) -> int:
    return len(folio_chain([observation(hit) for hit in hits]))


def observation(hit: PageHit) -> Observation:
    return Observation(hit.pdf, hit.value, hit.block_id, hit.firm)


def furniture_numbers(hits: list[PageHit], accepted: frozenset[str]) -> set[str]:
    """Numerals that are furniture, not candidate headings.

    An accepted folio, a numeral in the fixed band, and a numeral beside its page's accepted
    folio. A numeral the widened band reached on a page with no folio stays a possible heading:
    a bare chapter number opens a chapter page there.
    """
    settled = {hit.pdf for hit in hits if hit.block_id in accepted}
    return {hit.block_id for hit in hits if hit.firm or hit.pdf in settled}


def header_spans(lines: list[Line], number_ids: set[str], pages: list[int]) -> list[RunningHeader]:
    """Running headers grouped into contiguous page spans."""
    extents = _extents(lines)
    pool = [
        line
        for line in lines
        if line.y_frac <= _top_limit(extents[line.pdf_page], HEADER_BAND, HEADER_DEPTH)
        and _header_line(line, number_ids)
    ]
    by_key: dict[str, list[Line]] = defaultdict(list)
    for line in pool:
        by_key[header_key(line.text)].append(line)
    band_pages = {line.pdf_page for line in pool}
    established = len(band_pages) >= HEADER_MIN_PAGES
    kept = [line for line in pool if _kept(header_key(line.text), by_key, established)]
    return _spans(kept, pages)


def _hit(line: Line) -> PageHit | None:
    if line.width_frac > NARROW_WIDTH:
        return None
    token = _numeral(line.text)
    if token is None:
        return None
    scheme, value = token
    return PageHit(line.pdf_page, value, scheme, line.block_id)


def _numeral(text: str) -> tuple[str, int] | None:
    cleaned = re.sub(r"[\s|]+", "", text).strip(".-")
    if not cleaned or len(cleaned) > 8:
        return None
    if re.fullmatch(r"\d{1,4}", cleaned):
        value = int(cleaned)
        if value < 1:
            return None
        return ("arabic", value)
    roman = roman_value(cleaned)
    if roman is None or roman < 1:
        return None
    return ("roman", roman)


def _outer(line: Line) -> bool:
    return line.center_frac < OUTER_MARGIN or line.center_frac > 1 - OUTER_MARGIN


def _centered(line: Line) -> bool:
    return CENTER_LOW <= line.center_frac <= CENTER_HIGH


def _header_line(line: Line, number_ids: set[str]) -> bool:
    if line.block_id in number_ids:
        return False
    text = norm_space(line.text)
    if not text or _CONTENTS_TITLE.match(text) or _LEADERS.search(text):
        return False
    if len(text) > HEADER_MAX_CHARS or len(text.split()) > HEADER_MAX_WORDS:
        return False
    if _numeral(text) is not None or standalone_section_title(text):
        return False
    parts = split_heading(text)
    return not (parts is not None and parts.number)


def _kept(key: str, by_key: dict[str, list[Line]], established: bool) -> bool:
    if len(key) < 2:
        return False
    pages = {line.pdf_page for line in by_key[key]}
    return len(pages) >= HEADER_REPEAT or established


def _spans(lines: list[Line], pages: list[int]) -> list[RunningHeader]:
    index = {pdf: position for position, pdf in enumerate(pages)}
    grouped: dict[str, list[Line]] = defaultdict(list)
    for line in lines:
        grouped[header_key(line.text)].append(line)
    spans: list[RunningHeader] = []
    for group in grouped.values():
        ordered = sorted(group, key=lambda line: index[line.pdf_page])
        spans.extend(_runs(ordered, index))
    spans.sort(key=lambda span: (span.pdf_start, span.text))
    return spans


def _runs(lines: list[Line], index: dict[int, int]) -> list[RunningHeader]:
    runs: list[list[Line]] = [[lines[0]]]
    for line in lines[1:]:
        previous = runs[-1][-1].pdf_page
        if (
            index[line.pdf_page] == index[previous] + 1 and line.pdf_page != previous
        ) or line.pdf_page == previous:
            runs[-1].append(line)
        else:
            runs.append([line])
    return [_span(run) for run in runs]


def _span(lines: list[Line]) -> RunningHeader:
    ordered = sorted(lines, key=lambda line: (line.pdf_page, line.x0))
    return RunningHeader(
        text=ordered[0].text,
        pdf_start=ordered[0].pdf_page,
        pdf_end=ordered[-1].pdf_page,
        block_ids=[line.block_id for line in ordered],
    )
