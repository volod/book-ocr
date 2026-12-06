"""The longest consistent series of printed page numbers, with the breaks a scan can carry.

A step keeps pace when the printed number advances by at least one and by at most the number of
PDF pages. A scan can also lose printed pages (the number jumps further than the PDF did) or
repeat a run of them (the number falls back). Such a break costs `BREAK_COST` observations, so it
is taken only when the run beyond it is longer than that cost: one stray numeral never opens a
break, and every break the fit takes is recorded rather than smoothed over.
"""

import itertools
from dataclasses import dataclass
from typing import Literal

from book_ocr.recovery.document.structure.constants import FOLIO_BREAK_COST

BreakKind = Literal["missing", "repeat"]


@dataclass(frozen=True)
class Observation:
    """One numeral the furniture read as a folio candidate."""

    pdf: int
    value: int
    block_id: str
    # Read inside the fixed band rather than one widened to follow the page's text. On an
    # otherwise equal fit, the series with more such observations wins.
    firm: bool = True


@dataclass(frozen=True)
class FolioBreak:
    """Where the series resumes after printed pages the scan lacks or repeats."""

    kind: BreakKind
    before: Observation
    after: Observation


def keeps_pace(left: Observation, right: Observation) -> bool:
    """The printed number advanced by at least one and by no more than the PDF did."""
    d_pdf = right.pdf - left.pdf
    d_value = right.value - left.value
    return d_pdf > 0 and 1 <= d_value <= d_pdf


def folio_chain(obs: list[Observation]) -> list[Observation]:
    """The highest-scoring series: observations, less `FOLIO_BREAK_COST` for each break."""
    ordered = sorted(obs, key=lambda item: (item.pdf, item.value))
    count = len(ordered)
    if count == 0:
        return []
    score = [(1, 0, int(item.firm)) for item in ordered]
    previous = [-1] * count
    for end in range(count):
        _relax(ordered, score, previous, end)
    best = max(range(count), key=lambda index: (score[index], index))
    chain: list[Observation] = []
    cursor = best
    while cursor >= 0:
        chain.append(ordered[cursor])
        cursor = previous[cursor]
    chain.reverse()
    return chain


def folio_breaks(chain: list[Observation]) -> list[FolioBreak]:
    """Each place the chain left the pace, in PDF order."""
    found: list[FolioBreak] = []
    for left, right in itertools.pairwise(chain):
        if keeps_pace(left, right):
            continue
        kind: BreakKind = "missing" if right.value > left.value else "repeat"
        found.append(FolioBreak(kind, left, right))
    return found


def _relax(
    ordered: list[Observation],
    score: list[tuple[int, int, int]],
    previous: list[int],
    end: int,
) -> None:
    """Best (observations less break costs, exact steps, firm observations) ending at `end`."""
    target = ordered[end]
    for start in range(end):
        source = ordered[start]
        if source.pdf >= target.pdf:
            continue
        count, exact, firm = score[start]
        firm += int(target.firm)
        if keeps_pace(source, target):
            exact += int(target.value - source.value == target.pdf - source.pdf)
            candidate = (count + 1, exact, firm)
        else:
            candidate = (count + 1 - FOLIO_BREAK_COST, exact, firm)
        if candidate <= score[end]:
            continue
        score[end] = candidate
        previous[end] = start
