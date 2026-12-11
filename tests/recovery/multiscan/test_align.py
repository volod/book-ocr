"""Alignment: text decides which page is which; the folio decides the order."""

from book_ocr.recovery.multiscan.align import align
from tests.recovery.multiscan.pages import page, scan, words


def _layout(slots: tuple) -> list[tuple[str, list[tuple[int, int]]]]:
    return [
        (slot.printed or "-", [(c.scan, c.page.pdf_page) for c in slot.candidates])
        for slot in slots
    ]


def test_pages_with_one_text_share_a_slot_whatever_their_folios_say() -> None:
    a = scan("a", page(1, words("p1"), "1"), page(2, words("p2"), "2"), page(3, words("p3"), "3"))
    # The second scan's last folio was fitted wrongly: text still puts it with p. 3.
    b = scan("b", page(1, words("p1"), "1"), page(2, words("p3"), "2", observed=False))

    result = align([a, b])

    assert _layout(result.slots) == [
        ("1", [(0, 1), (1, 1)]),
        ("2", [(0, 2)]),
        ("3", [(0, 3), (1, 2)]),
    ]
    assert result.conflicts == ()


def test_one_number_on_two_different_texts_is_a_conflict_and_both_pages_stay() -> None:
    a = scan("a", page(1, words("p1"), "1"), page(2, words("p2"), "2"))
    b = scan("b", page(1, words("p1"), "1"), page(2, words("other"), "2"))

    result = align([a, b])

    assert [slot.slot_id for slot in result.slots] == ["arabic:1", "arabic:2", "arabic:2#2"]
    (conflict,) = result.conflicts
    assert (conflict.printed, conflict.scan, conflict.other_scan) == ("2", 1, 0)
    assert conflict.similarity < 0.2


def test_a_noisy_reading_of_one_page_still_joins_by_its_number() -> None:
    text = words("p2", 60).split()
    noisy = " ".join(word if index % 3 else "x" + word for index, word in enumerate(text))
    a = scan("a", page(1, " ".join(text), "2"))
    b = scan("b", page(1, noisy, "2"))

    result = align([a, b])

    assert _layout(result.slots) == [("2", [(0, 1), (1, 1)])]


def test_a_copy_joins_its_first_copy_and_is_not_a_new_slot() -> None:
    a = scan(
        "a",
        page(1, words("p1"), "1"),
        page(2, words("p2"), "2"),
        page(3, words("p1"), None, copy_of=1),
    )

    assert _layout(align([a]).slots) == [("1", [(0, 1), (0, 3)]), ("2", [(0, 2)])]


def test_short_unnumbered_pages_join_by_place_and_sort_before_the_numbers() -> None:
    a = scan("a", page(1, "Handbook"), page(2, ""), page(3, words("p1"), "1"))
    b = scan("b", page(1, ""), page(2, words("p1"), "1"))

    result = align([a, b])

    # The blank page after the cover in one scan is not the other's first blank: places differ.
    assert _layout(result.slots) == [
        ("-", [(0, 1), (1, 1)]),
        ("-", [(0, 2)]),
        ("1", [(0, 3), (1, 2)]),
    ]


def test_an_unnumbered_plate_sorts_after_the_page_before_it() -> None:
    a = scan("a", page(1, words("p1"), "1"), page(2, words("plate")), page(3, words("p2"), "2"))
    b = scan("b", page(1, words("p1"), "1"), page(2, words("p2"), "2"))

    result = align([b, a])

    assert _layout(result.slots) == [
        ("1", [(0, 1), (1, 1)]),
        ("-", [(1, 2)]),
        ("2", [(0, 2), (1, 3)]),
    ]
