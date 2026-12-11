"""Rank a slot's candidates by a fixed order of readings a reader can check.

In order: the page recovered, it carries no dark or partial defect, it has content words, no
region of it went unread, fewer uncertain spans, more content words. Candidates equal on all six
are a tie, which the preferred scan and then the first copy break. The preferred scan has the
fewest uncertain spans per content word and then the fewest failed pages, so a merge switches
sources only where a page reads better. Nothing is averaged, so a failed or blank page never wins
on the strength of its other readings.
"""

from collections.abc import Sequence
from dataclasses import dataclass

from book_ocr.recovery.multiscan.align import Slot
from book_ocr.recovery.multiscan.constants import SEVERE_DEFECTS
from book_ocr.recovery.multiscan.groups import Candidate

Quality = tuple[int, int, int, int, int, int]
_CRITERIA = (
    ("recovered", "failed"),
    ("undamaged", "dark or partial"),
    ("text", "no content words"),
    ("fully read", "an unread region"),
    ("fewer uncertain spans", ""),
    ("more content words", ""),
)


@dataclass(frozen=True, slots=True)
class Ranked:
    """A slot's winner, the scans whose best candidate equals it, and why it won."""

    winner: int
    leaders: frozenset[int]
    decided: bool
    reason: str


def quality(candidate: Candidate) -> Quality:
    page = candidate.page
    return (
        int(not page.failed),
        int(not SEVERE_DEFECTS.intersection(page.defects)),
        int(page.words > 0),
        int(page.coverage != "omission"),
        -page.uncertain,
        page.words,
    )


def rank(slot: Slot, preference: Sequence[int]) -> Ranked:
    """The winning candidate's index in `slot.candidates` and the reason it won.

    `preference` lists scan indexes, most preferred first, for breaking a tie.
    """
    order = sorted(
        range(len(slot.candidates)),
        key=lambda i: _sort_key(slot.candidates[i], preference),
    )
    winner = order[0]
    best = quality(slot.candidates[winner])
    by_scan: dict[int, Quality] = {}
    for candidate in slot.candidates:
        mine = quality(candidate)
        by_scan[candidate.scan] = max(by_scan.get(candidate.scan, mine), mine)
    leaders = frozenset(scan for scan, value in by_scan.items() if value == best)
    decided = len(by_scan) > 1 and len(leaders) == 1
    return Ranked(winner, leaders, decided, _reason(slot, winner, by_scan, decided))


def _sort_key(
    candidate: Candidate, preference: Sequence[int]
) -> tuple[tuple[int, ...], int, int, int]:
    negated = tuple(-value for value in quality(candidate))
    copy = int(candidate.page.copy_of is not None)
    return (negated, preference.index(candidate.scan), copy, candidate.page.pdf_page)


def _reason(slot: Slot, winner: int, by_scan: dict[int, Quality], decided: bool) -> str:
    chosen = slot.candidates[winner]
    if len(by_scan) == 1:
        if len(slot.candidates) > 1:
            return "only scan holding it; best of its copies"
        return "only scan holding it"
    if not decided:
        return "tie; the preferred scan"
    runner_up = max(value for scan, value in by_scan.items() if scan != chosen.scan)
    return describe(quality(chosen), runner_up)


def describe(better: Quality, worse: Quality) -> str:
    """The first reading on which `better` beats `worse`, in words."""
    for index, (good, bad) in enumerate(_CRITERIA):
        if better[index] == worse[index]:
            continue
        if index == 4:
            return f"{good} ({-better[index]} vs {-worse[index]})"
        if index == 5:
            return f"{good} ({better[index]} vs {worse[index]})"
        return f"{good}; the other scan's page is {bad}"
    return "tie"
