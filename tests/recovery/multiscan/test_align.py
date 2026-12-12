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


def test_a_close_cover_does_not_claim_the_better_matching_title_leaf() -> None:
    title = [f"title{index}" for index in range(40)]
    cover = [*title[:30], *(f"cover{index}" for index in range(10))]
    a = scan("a", page(1, " ".join(cover)), page(2, " ".join(title)))
    b = scan("b", page(1, " ".join(title)))

    for sources in ([a, b], [b, a]):
        slots = align(sources).slots
        assert len(slots) == 2
        paired = next(slot for slot in slots if len(slot.candidates) == 2)
        assert {(sources[node.scan].label, node.page.pdf_page) for node in paired.candidates} == {
            ("a", 2),
            ("b", 1),
        }


def _different_readings(seed: str) -> tuple[str, str]:
    common = [f"{seed}word{index}" for index in range(120)]
    left = [f"{seed}left{index}" for index in range(80)]
    right = [f"{seed}right{index}" for index in range(80)]
    return " ".join(common + left), " ".join(common + right)


def test_an_exact_match_corroborates_adjacent_noisy_pages_until_a_pdf_gap() -> None:
    first = _different_readings("first")
    second = _different_readings("second")
    after_gap = _different_readings("gap")
    a = scan(
        "a",
        page(10, words("anchor")),
        page(11, first[0]),
        page(12, second[0]),
        page(14, after_gap[0]),
    )
    b = scan(
        "b",
        page(20, words("anchor")),
        page(21, first[1]),
        page(22, second[1]),
        page(23, after_gap[1]),
    )

    slots = align([a, b]).slots

    assert sorted(tuple(c.page.pdf_page for c in slot.candidates) for slot in slots) == [
        (10, 20),
        (11, 21),
        (12, 22),
        (14,),
        (23,),
    ]


def test_weaker_neighbours_cannot_overrule_disagreeing_read_folios() -> None:
    first, second = _different_readings("body")
    a = scan("a", page(1, words("anchor"), "1"), page(2, first, "2"))
    b = scan("b", page(1, words("anchor"), "1"), page(2, second, "4"))

    assert [slot.slot_id for slot in align([a, b]).slots] == ["arabic:1", "arabic:2", "arabic:4"]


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


def test_unnumbered_slots_follow_the_folios_corroborated_in_another_scan() -> None:
    a = scan(
        "a",
        page(1, words("ten"), "10"),
        page(2, words("eleven")),
        page(3, words("plate")),
        page(4, words("unique")),
    )
    b = scan(
        "b",
        page(1, words("ten"), "10"),
        page(2, words("eleven"), "11"),
        page(3, words("plate")),
        page(4, words("twelve"), "12"),
    )

    assert _layout(align([a, b]).slots) == [
        ("10", [(0, 1), (1, 1)]),
        ("11", [(0, 2), (1, 2)]),
        ("-", [(0, 3), (1, 3)]),
        ("-", [(0, 4)]),
        ("12", [(1, 4)]),
    ]


def test_a_short_scan_does_not_pull_the_title_ahead_of_earlier_front_matter() -> None:
    a = scan("a", page(1, words("cover")), page(2, words("imprint")), page(3, words("title")))
    b = scan("b", page(1, words("title")))

    assert _layout(align([a, b]).slots) == [
        ("-", [(0, 1)]),
        ("-", [(0, 2)]),
        ("-", [(0, 3), (1, 1)]),
    ]
