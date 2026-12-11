"""Anchors and the text key: passages chosen by a hash of their own words.

A shingle is SHINGLE_WORDS consecutive words. It is kept when enough of its words are long and
every word occurs at least MIN_SEEN times in the text. Its 64-bit BLAKE2b hash makes it an
anchor when the hash falls in the lowest 1/SAMPLE_RATE of the range. The text key is the low
32 bits of the KEY_TOKENS smallest anchor hashes. Whether a shingle is an anchor depends only
on the shingle and on the word counts, and more text never lowers a count, so adding pages
only adds anchors.
"""

import hashlib
from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass

from book_ocr.contracts.identity import KeyToken, TextKey
from book_ocr.recovery.identity.constants import (
    HASH_BYTES,
    HASH_PERSON,
    KEY_TOKENS,
    LONG_WORD,
    MIN_ANCHORS,
    MIN_LONG_WORDS,
    MIN_SEEN,
    SAMPLE_RATE,
    SHINGLE_WORDS,
    TOKEN_MASK,
)
from book_ocr.recovery.identity.words import is_unspaced

_LIMIT = (1 << (8 * HASH_BYTES)) // SAMPLE_RATE


@dataclass(frozen=True, slots=True)
class PageWords:
    """The reliable words of one PDF page, in reading order."""

    pdf_page: int
    words: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class Anchor:
    """Where an anchor first occurs, and the normalized passage it hashes."""

    pdf_page: int
    passage: str


@dataclass(frozen=True, slots=True)
class AnchorSet:
    """Every anchor of a text, by hash, and how many words the text held."""

    anchors: dict[int, Anchor]
    words: int

    def hashes(self) -> frozenset[int]:
        return frozenset(self.anchors)


def shingle_hash(passage: str) -> int:
    """The 64-bit hash of one normalized passage."""
    digest = hashlib.blake2b(passage.encode("utf-8"), digest_size=HASH_BYTES, person=HASH_PERSON)
    return int.from_bytes(digest.digest(), "big")


def anchor_set(pages: Sequence[PageWords]) -> AnchorSet:
    """The anchors of the pages' words, read as one stream in page order."""
    stream = [(page.pdf_page, word) for page in pages for word in page.words]
    seen = Counter(word for _, word in stream)
    anchors: dict[int, Anchor] = {}
    for start in range(len(stream) - SHINGLE_WORDS + 1):
        window = [word for _, word in stream[start : start + SHINGLE_WORDS]]
        if not _kept(window, seen):
            continue
        passage = " ".join(window)
        value = shingle_hash(passage)
        if value < _LIMIT and value not in anchors:
            anchors[value] = Anchor(stream[start][0], passage)
    return AnchorSet(anchors, len(stream))


def text_key(found: AnchorSet, printed: dict[int, str | None]) -> TextKey:
    """The text key of an anchor set; no tokens below MIN_ANCHORS anchors."""
    tokens: list[KeyToken] = []
    if len(found.anchors) >= MIN_ANCHORS:
        for value in sorted(found.anchors)[:KEY_TOKENS]:
            anchor = found.anchors[value]
            tokens.append(
                KeyToken(
                    token=token_hex(value),
                    passage=anchor.passage,
                    pdf_page=anchor.pdf_page,
                    printed=printed.get(anchor.pdf_page),
                )
            )
    return TextKey(
        shingle_words=SHINGLE_WORDS,
        sample_rate=SAMPLE_RATE,
        words=found.words,
        anchors=len(found.anchors),
        tokens=tokens,
    )


def token_hex(value: int) -> str:
    """The low 32 bits of an anchor hash, as eight hex digits."""
    return f"{value & TOKEN_MASK:08x}"


def anchor_hex(value: int) -> str:
    """A whole anchor hash, as sixteen hex digits."""
    return f"{value:0{2 * HASH_BYTES}x}"


def _kept(window: list[str], seen: Counter[str]) -> bool:
    if any(seen[word] < MIN_SEEN for word in window):
        return False
    long_words = sum(len(word) >= LONG_WORD or is_unspaced(word) for word in window)
    return long_words >= MIN_LONG_WORDS
