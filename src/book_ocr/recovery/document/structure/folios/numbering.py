"""A monotone fit from PDF pages to printed pages, broken only where the scan breaks it.

Observations are the numerals furniture picked. A step is kept when the printed number
advances by at most the number of PDF pages. An interior page with no numeral is a gap
when the printed numbers kept pace, and an unnumbered plate when they did not. Pages
before either series are front matter. The fit does not invent a number past the series
except for the single page touching each end of a pure offset. A scan that lacks or repeats
printed pages breaks the series ([folio_chain](folio_chain.py)): the break is recorded, the
pages between its two observations are unsure, and a printed number the scan repeats is an
ambiguous folio.
"""

import itertools
from collections import defaultdict
from dataclasses import dataclass

from book_ocr.contracts.structure import NumberScheme, PageStatus, PrintedPage
from book_ocr.recovery.document.structure.folios.folio_chain import (
    FolioBreak,
    Observation,
    folio_breaks,
    folio_chain,
    keeps_pace,
)
from book_ocr.recovery.document.structure.folios.furniture import PageHit, observation
from book_ocr.recovery.document.structure.text import int_to_roman
from book_ocr.recovery.pipeline.ranges import page_id


@dataclass(frozen=True)
class _Assigned:
    value: int | None
    status: PageStatus
    block_id: str | None
    fallback: bool


@dataclass(frozen=True)
class PageNumbering:
    """The mapping for every configured page, the breaks in each series, and repeated folios."""

    pages: list[PrintedPage]
    breaks: list[tuple[NumberScheme, FolioBreak]]
    ambiguous: list[str]
    accepted: frozenset[str]


def page_numbering(
    pages: list[int], hits: list[PageHit], page_count: int, contents: set[int]
) -> PageNumbering:
    """The printed-page mapping for every configured PDF page, in order."""
    roman_chain = folio_chain([observation(hit) for hit in hits if hit.scheme == "roman"])
    roman_contents = _roman_contents(contents, roman_chain)
    eligible = [hit for hit in hits if hit.scheme != "arabic" or hit.pdf not in roman_contents]
    arabic_chain = folio_chain([observation(hit) for hit in eligible if hit.scheme == "arabic"])
    arabic = _series(arabic_chain, pages)
    roman = _series(roman_chain, pages)
    _extend_edges(arabic, roman, pages)
    breaks: list[tuple[NumberScheme, FolioBreak]] = [
        *(("roman", item) for item in folio_breaks(roman_chain)),
        *(("arabic", item) for item in folio_breaks(arabic_chain)),
    ]
    accepted = frozenset(item.block_id for item in (*arabic_chain, *roman_chain))
    return PageNumbering(
        pages=[_printed(pdf, arabic, roman, page_count) for pdf in pages],
        breaks=breaks,
        ambiguous=_ambiguous(eligible, accepted),
        accepted=accepted,
    )


def _roman_contents(contents: set[int], roman: list[Observation]) -> set[int]:
    """Arabic numerals in contents bounded by Roman folios are references, not folios."""
    if len(roman) < 2:
        return set()
    return {pdf for pdf in contents if roman[0].pdf <= pdf <= roman[-1].pdf}


def _ambiguous(hits: list[PageHit], accepted: frozenset[str]) -> list[str]:
    """A number two pages claim as their folio, even when only one fits the series.

    A numeral beside the folio the series accepted on its page (a section number read without
    its point) claims nothing: that page's folio is already read.
    """
    settled = {hit.pdf for hit in hits if hit.block_id in accepted}
    claimants: dict[tuple[str, int], set[int]] = defaultdict(set)
    for hit in hits:
        if hit.pdf in settled and hit.block_id not in accepted:
            continue
        claimants[hit.scheme, hit.value].add(hit.pdf)
    return [
        int_to_roman(value) if scheme == "roman" else str(value)
        for (scheme, value), pdfs in sorted(claimants.items())
        if len(pdfs) > 1
    ]


def _series(chain: list[Observation], pages: list[int]) -> dict[int, _Assigned]:
    assigned = {item.pdf: _Assigned(item.value, "observed", item.block_id, False) for item in chain}
    for left, right in itertools.pairwise(chain):
        assigned.update(_interval(left, right, pages))
    return assigned


def _interval(left: Observation, right: Observation, pages: list[int]) -> dict[int, _Assigned]:
    interior = [pdf for pdf in pages if left.pdf < pdf < right.pdf]
    if not interior:
        return {}
    if not keeps_pace(left, right):
        return {pdf: _unsure() for pdf in interior}
    unnumbered = (right.pdf - left.pdf) - (right.value - left.value)
    numbered = (right.pdf - left.pdf - 1) - unnumbered
    if unnumbered == 0:
        return {pdf: _gap(left.value + (pdf - left.pdf)) for pdf in interior}
    if numbered == 0:
        return {pdf: _plate() for pdf in interior}
    return {pdf: _unsure() for pdf in interior}


def _gap(value: int) -> _Assigned:
    return _Assigned(value, "gap", None, True)


def _plate() -> _Assigned:
    return _Assigned(None, "unnumbered", None, False)


def _unsure() -> _Assigned:
    return _Assigned(None, "unnumbered", None, True)


def _extend_edges(
    arabic: dict[int, _Assigned],
    roman: dict[int, _Assigned],
    pages: list[int],
) -> None:
    """One inferred page at each end of a pure offset, never across the other series."""
    first_arabic = min(arabic) if arabic else None
    last_roman = max(roman) if roman else None
    roman_allow = {pdf for pdf in pages if first_arabic is None or pdf < first_arabic}
    arabic_allow = {pdf for pdf in pages if last_roman is None or pdf > last_roman}
    _extend(roman, roman_allow)
    _extend(arabic, arabic_allow)


def _extend(assigned: dict[int, _Assigned], allow: set[int]) -> None:
    observed = [pdf for pdf, item in assigned.items() if item.status == "observed"]
    if len(observed) < 2:
        return
    observed.sort()
    offset = assigned[observed[0]].value
    if offset is None or not _pure(assigned, observed):
        return
    offset -= observed[0]
    for edge in (observed[0] - 1, observed[-1] + 1):
        if edge not in allow or edge in assigned:
            continue
        predicted = edge + offset
        if predicted >= 1:
            assigned[edge] = _gap(predicted)


def _pure(assigned: dict[int, _Assigned], observed: list[int]) -> bool:
    for left, right in itertools.pairwise(observed):
        left_value = assigned[left].value
        right_value = assigned[right].value
        if left_value is None or right_value is None:
            return False
        if right_value - left_value != right - left:
            return False
    return True


def _printed(
    pdf: int,
    arabic: dict[int, _Assigned],
    roman: dict[int, _Assigned],
    page_count: int,
) -> PrintedPage:
    chosen, series = _choose(pdf, arabic, roman)
    scheme: NumberScheme = series if chosen.status in {"observed", "gap"} else "none"
    return PrintedPage(
        pdf_page=pdf,
        page_id=page_id(pdf, page_count),
        printed=_label(chosen, series),
        scheme=scheme,
        status=chosen.status,
        block_id=chosen.block_id,
        fallback=chosen.fallback,
    )


def _choose(
    pdf: int, arabic: dict[int, _Assigned], roman: dict[int, _Assigned]
) -> tuple[_Assigned, NumberScheme]:
    first_arabic = min(arabic) if arabic else None
    first_roman = min(roman) if roman else None
    last_roman = max(roman) if roman else None
    if first_arabic is not None and pdf >= first_arabic and pdf in arabic:
        return arabic[pdf], "arabic"
    if first_roman is not None and first_roman <= pdf <= (last_roman or pdf) and pdf in roman:
        return roman[pdf], "roman"
    if _before(pdf, first_roman, first_arabic):
        return _Assigned(None, "front-matter", None, False), "none"
    if arabic or roman:
        return _unsure(), "none"
    return _unsure(), "none"


def _before(pdf: int, first_roman: int | None, first_arabic: int | None) -> bool:
    bounds = [bound for bound in (first_roman, first_arabic) if bound is not None]
    return bool(bounds) and pdf < min(bounds)


def _label(assigned: _Assigned, scheme: str) -> str | None:
    if assigned.value is None:
        return None
    if scheme == "roman":
        return int_to_roman(assigned.value)
    return str(assigned.value)
