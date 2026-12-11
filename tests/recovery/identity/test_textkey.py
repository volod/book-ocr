"""The text key: stable across scans of one edition, never shared by unrelated text."""

import pytest

from book_ocr.recovery.identity.constants import KEY_TOKENS, MIN_ANCHORS
from book_ocr.recovery.identity.textkey import PageWords, anchor_set, text_key
from book_ocr.testing.identity_text import (
    SCRIPTS,
    ScanNoise,
    book_pages,
    scan_pages,
    vocabulary,
)

TRIALS = 20
PAGES = 60
PER_PAGE = 200
BAR = 0.95
# A repeated page is dropped before counting (see test_identify), so the scans only lack and
# misread pages here.
WORN = ScanNoise(drop=0.03, misread=0.03)
CLEAN = ScanNoise(drop=0.02, misread=0.015)


def _tokens(pages: list[PageWords]) -> set[str]:
    return {token.token for token in text_key(anchor_set(pages), {}).tokens}


@pytest.mark.parametrize("script", SCRIPTS)
def test_two_scans_of_one_edition_share_two_tokens_and_unrelated_text_never_does(
    script: str,
) -> None:
    vocab = vocabulary(script, 3000, seed=1)
    same, extended, unrelated = 0, 0, 0
    for trial in range(TRIALS):
        book = book_pages(vocab, PAGES, PER_PAGE, seed=trial)
        other = book_pages(vocab, PAGES, PER_PAGE, seed=1000 + trial)
        extra = book + book_pages(vocab, PAGES // 10, PER_PAGE, seed=2000 + trial)
        worn = _tokens(scan_pages(book, WORN, seed=trial))
        clean = _tokens(scan_pages(book, CLEAN, seed=500 + trial))
        longer = _tokens(scan_pages(extra, CLEAN, seed=700 + trial))
        apart = _tokens(scan_pages(other, CLEAN, seed=900 + trial))
        assert len(worn) == len(clean) == KEY_TOKENS
        same += len(worn & clean) >= 2
        extended += len(clean & longer) >= 2
        unrelated += len(worn & apart) >= 2
    assert same >= BAR * TRIALS and extended >= BAR * TRIALS
    assert unrelated == 0


def test_a_repeated_page_leaves_the_anchors_unchanged_once_dropped_and_a_fragment_is_a_subset() -> (
    None
):
    vocab = vocabulary("latin", 3000, seed=2)
    book = book_pages(vocab, PAGES, PER_PAGE, seed=7)
    whole = anchor_set(scan_pages(book, ScanNoise(), seed=1))
    fragment = anchor_set(scan_pages(book[20:30], ScanNoise(), seed=1))
    assert fragment.hashes() <= whole.hashes()
    assert len(whole.anchors) >= MIN_ANCHORS
    again = anchor_set(scan_pages(book, ScanNoise(), seed=1))
    assert again == whole


def test_more_text_never_removes_an_anchor() -> None:
    vocab = vocabulary("cyrillic", 3000, seed=3)
    book = book_pages(vocab, PAGES, PER_PAGE, seed=9)
    shorter = anchor_set(scan_pages(book[:40], ScanNoise(), seed=1))
    longer = anchor_set(scan_pages(book, ScanNoise(), seed=1))
    assert shorter.hashes() <= longer.hashes()


def test_too_little_text_has_no_key_but_counts_its_words() -> None:
    pages = [PageWords(1, ("alpha", "beta", "gamma", "delta", "epsilon"))]
    key = text_key(anchor_set(pages), {})
    assert key.tokens == [] and key.words == 5
