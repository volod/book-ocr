"""Ranking: a fixed order of readings; ties go to the preferred scan."""

import pytest

from book_ocr.recovery.multiscan.align import align
from book_ocr.recovery.multiscan.rank import rank
from tests.recovery.multiscan.pages import page, scan, words

TEXT = words("p1")


@pytest.mark.parametrize(
    ("better", "worse", "reason"),
    [
        (page(1, TEXT, "1", uncertain=9), page(1, TEXT, "1", failed=True), "recovered"),
        (page(1, TEXT, "1", uncertain=9), page(1, TEXT, "1", defects=("dark",)), "undamaged"),
        (page(1, TEXT, "1", uncertain=1), page(1, TEXT, "1", coverage="omission"), "fully read"),
        (
            page(1, TEXT, "1", uncertain=1),
            page(1, TEXT, "1", uncertain=4),
            "fewer uncertain spans (1 vs 4)",
        ),
        (page(1, TEXT + " more", "1"), page(1, TEXT, "1"), "more content words (41 vs 40)"),
    ],
)
def test_the_first_better_reading_decides(better: object, worse: object, reason: str) -> None:
    for first, second in ((better, worse), (worse, better)):
        slots = align([scan("a", first), scan("b", second)]).slots  # type: ignore[arg-type]
        ranked = rank(slots[0], [0, 1])
        winner = slots[0].candidates[ranked.winner]
        assert winner.page is better
        assert ranked.decided
        assert ranked.reason.startswith(reason)


def test_equal_pages_tie_and_go_to_the_preferred_scan() -> None:
    slots = align([scan("a", page(1, TEXT, "1")), scan("b", page(1, TEXT, "1"))]).slots

    for preference, expected in (([0, 1], 0), ([1, 0], 1)):
        ranked = rank(slots[0], preference)
        assert slots[0].candidates[ranked.winner].scan == expected
        assert (ranked.decided, ranked.leaders, ranked.reason) == (
            False,
            frozenset({0, 1}),
            "tie; the preferred scan",
        )


def test_a_page_only_one_scan_holds_wins_without_a_contest() -> None:
    slots = align([scan("a", page(1, TEXT, "1"), page(2, TEXT, None, copy_of=1))]).slots

    ranked = rank(slots[0], [0])
    assert slots[0].candidates[ranked.winner].page.copy_of is None
    assert ranked.reason == "only scan holding it; best of its copies"
