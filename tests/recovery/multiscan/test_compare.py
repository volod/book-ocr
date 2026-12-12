"""The comparison keys every planted page, counts a repeat once, and recommends the planted choice."""

from pathlib import Path

import pytest

from book_ocr.contracts.multiscan import ScanComparison
from book_ocr.recovery.multiscan.compare import compare_results
from book_ocr.recovery.multiscan.report import write_comparison
from book_ocr.testing.multiscan import COVER, EDITION

WORN_CITATION = (
    "Example, A. (2019). Spacecraft Handbook: Systems and Operations (2nd ed.). "
    "Orbit House Press. ISBN 9781234567897."
)
# The clean scan lacks the title page; its last page's colophon still names the edition.
CLEAN_CITATION = "Untitled book (2nd ed.). (2019). Orbit House Press. ISBN 9781234567897."

# The slot each planted edition page lands in, and which input wins it (0 worn, 1 clean).
PLANTED_WINNER = {COVER: 0, "contents": 1, **{str(n): 1 for n in range(1, 11)}, "9": 0}


def _edition_page(record: ScanComparison, position: int) -> str:
    slot = record.slots[position]
    return slot.printed if slot.printed is not None else EDITION[position]


def test_every_page_lands_in_its_planted_slot_once(worn_and_clean: tuple[Path, Path]) -> None:
    record = compare_results(list(worn_and_clean)).record

    assert [_edition_page(record, i) for i in range(len(record.slots))] == list(EDITION)
    worn, clean = record.scans
    assert (worn.pdf_pages, worn.slots_held, worn.duplicates) == (14, 12, 2)
    assert (clean.pdf_pages, clean.slots_held, clean.duplicates) == (10, 10, 0)
    # Each repeat of pp. 3-4 is a second candidate for its slot, never a new slot.
    for printed in ("3", "4"):
        (slot,) = [slot for slot in record.slots if slot.printed == printed]
        copies = [c for c in slot.candidates if c.scan == 0]
        assert [c.copy_of is None for c in copies] == [True, False]
    assert record.missing_everywhere == []


def test_each_scan_reports_its_planted_gap_and_quality(worn_and_clean: tuple[Path, Path]) -> None:
    worn, clean = compare_results(list(worn_and_clean)).record.scans

    assert (worn.lacks, worn.lacks_unnumbered) == ([], 0)
    assert (clean.lacks, clean.lacks_unnumbered) == (["9"], 1)
    assert worn.uncertain_spans == 2 and clean.uncertain_spans == 0
    assert (worn.unique_content_slots, clean.unique_content_slots) == (2, 0)
    assert (worn.wins, clean.wins) == (0, 2)


def test_merge_is_recommended_with_the_worn_scan_contribution(
    worn_and_clean: tuple[Path, Path],
) -> None:
    record = compare_results(list(worn_and_clean)).record

    winners = {
        _edition_page(record, i): slot.candidates[slot.winner].scan
        for i, slot in enumerate(record.slots)
    }
    assert winners == PLANTED_WINNER
    recommendation = record.recommendation
    assert (recommendation.action, recommendation.scan) == ("merge", 1)
    worn = next(item for item in recommendation.contributions if item.scan == 0)
    assert (worn.printed, worn.unnumbered) == (["9"], 1)
    assert "clean lacks printed 9" in recommendation.summary
    decided = {slot.printed: slot.reason for slot in record.slots if slot.decided}
    assert decided == {
        "2": "fewer uncertain spans (0 vs 1)",
        "7": "fewer uncertain spans (0 vs 1)",
    }


def test_a_complete_clean_scan_is_recommended_alone(
    worn_and_clean: tuple[Path, Path], complete_clean: Path
) -> None:
    worn, _ = worn_and_clean
    record = compare_results([worn, complete_clean], ["worn", "clean"]).record

    assert (record.recommendation.action, record.recommendation.scan) == ("use", 1)
    assert record.recommendation.summary.startswith("Use clean: it holds every page")
    assert record.scans[1].lacks == [] and record.scans[1].lacks_unnumbered == 0


def test_the_order_of_inputs_does_not_change_the_choice(worn_and_clean: tuple[Path, Path]) -> None:
    worn, clean = worn_and_clean
    record = compare_results([clean, worn]).record

    assert (record.recommendation.action, record.recommendation.scan) == ("merge", 0)
    assert [_edition_page(record, i) for i in range(len(record.slots))] == list(EDITION)


def test_the_report_and_record_are_written(
    worn_and_clean: tuple[Path, Path], tmp_path: Path
) -> None:
    record = compare_results(list(worn_and_clean)).record
    payload, markdown = write_comparison(record, tmp_path / "report")

    assert ScanComparison.model_validate_json(payload.read_text(encoding="utf-8")) == record
    text = markdown.read_text(encoding="utf-8")
    assert text.isascii()
    assert "**Recommendation:** Merge" in text
    assert "| Printed pages lacked | none | 9 |" in text
    assert "- printed 2: `clean` PDF 3, fewer uncertain spans (0 vs 1)" in text


def test_bad_inputs_are_refused(worn_and_clean: tuple[Path, Path], tmp_path: Path) -> None:
    worn, clean = worn_and_clean
    with pytest.raises(ValueError, match="at least two"):
        compare_results([worn])
    with pytest.raises(ValueError, match="named twice"):
        compare_results([worn, worn])
    with pytest.raises(ValueError, match="one label per result"):
        compare_results([worn, clean], ["only-one"])
    with pytest.raises(ValueError, match="not a book-ocr result"):
        compare_results([worn, tmp_path])


def test_a_scan_that_shares_few_pages_is_flagged_as_maybe_another_edition() -> None:
    from book_ocr.recovery.multiscan.compare import compare_profiles
    from tests.recovery.multiscan.pages import page, scan, unidentified, words

    book = scan("book", *(page(n, words(f"p{n}"), str(n)) for n in range(1, 5)))
    other = scan("other", *(page(n, words(f"q{n}"), str(n + 100)) for n in range(1, 4)))
    record = compare_profiles([book, other], [unidentified(book), unidentified(other)]).record

    assert [summary.shared_slots for summary in record.scans] == [0, 0]
    assert "Check that other is the same edition: it shares 0 of its 3 pages" in (
        record.recommendation.summary
    )


def test_each_scan_is_cited_and_one_edition_reads_same_edition(
    worn_and_clean: tuple[Path, Path], tmp_path: Path
) -> None:
    record = compare_results(list(worn_and_clean)).record

    assert [(s.citation, s.identity_level) for s in record.scans] == [
        (WORN_CITATION, "isbn"),
        (CLEAN_CITATION, "isbn"),
    ]
    (pair,) = record.relations
    assert (pair.scan, pair.other_scan, pair.relation) == (0, 1, "same-edition")
    assert pair.shared_isbns == ["9781234567897"] and not pair.refused
    assert "not one edition" not in record.recommendation.summary
    text = write_comparison(record, tmp_path)[1].read_text(encoding="utf-8")
    assert f"- `worn`: {WORN_CITATION} (level isbn)" in text
    assert "| `worn` / `clean` | same-edition | ISBN 9781234567897 is shared | 0 | - |" in text


def test_another_edition_is_named_in_the_recommendation(
    worn_and_clean: tuple[Path, Path], second_edition: Path
) -> None:
    worn, clean = worn_and_clean
    record = compare_results([worn, clean, second_edition]).record

    kinds = {(row.scan, row.other_scan): row.relation for row in record.relations}
    assert kinds == {(0, 1): "same-edition", (0, 2): "other-edition", (1, 2): "uncertain"}
    assert record.scans[2].citation.startswith("Example, A. (2023). Spacecraft Handbook")
    summary = record.recommendation.summary
    assert "worn and second are not one edition (other-edition: the title and creator agree" in (
        summary
    )
    assert (
        "Check that clean and second hold one edition: their identity records read uncertain."
        in (summary)
    )
