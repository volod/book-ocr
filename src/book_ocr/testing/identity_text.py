"""Synthetic book text in three scripts, and scans of it that lack, repeat, or misread pages.

The text is drawn from a generated vocabulary with a Zipf-like frequency, so words recur as
they do in a real book. A misreading changes one character of a word, which mostly makes a
non-word, as OCR noise does. Nothing here is a real book's text.
"""

import random
from dataclasses import dataclass

from book_ocr.recovery.identity.textkey import PageWords
from book_ocr.recovery.identity.words import words

LATIN = (
    "abcdefghijklmnopqrstuvwxyz\u00e1\u00e9\u00ed\u00f3\u00fa\u00fc\u00f6\u00e4\u00df\u00e7\u00f1"
)
CYRILLIC = "".join(chr(code) for code in range(0x430, 0x450)) + "\u0454\u0456\u0457\u0491"
HAN_FIRST = 0x4E00
HAN_SPAN = 3000
SCRIPTS = ("latin", "cyrillic", "han")
ZIPF = 1.05


@dataclass(frozen=True, slots=True)
class ScanNoise:
    """What a scan does to the book: pages it lacks or repeats, and words it misreads."""

    drop: float = 0.0
    repeat: float = 0.0
    misread: float = 0.0


def vocabulary(script: str, size: int, seed: int) -> list[str]:
    """``size`` distinct generated words of one script."""
    rng = random.Random(f"vocabulary-{script}-{seed}")
    found: set[str] = set()
    while len(found) < size:
        found.add(_word(script, rng))
    return sorted(found)


def book_pages(vocab: list[str], pages: int, per_page: int, seed: int) -> list[str]:
    """``pages`` pages of ``per_page`` words each, as text."""
    rng = random.Random(f"book-{seed}")
    weights = [1 / (rank + 1) ** ZIPF for rank in range(len(vocab))]
    joiner = "" if _unspaced(vocab) else " "
    return [joiner.join(rng.choices(vocab, weights, k=per_page)) for _ in range(pages)]


def scan_pages(pages: list[str], noise: ScanNoise, seed: int) -> list[PageWords]:
    """The reliable words of a scan of ``pages``: some lacked, some repeated, some misread."""
    rng = random.Random(f"scan-{seed}")
    found: list[PageWords] = []
    for text in pages:
        if rng.random() < noise.drop:
            continue
        copies = 2 if rng.random() < noise.repeat else 1
        for _ in range(copies):
            found.append(
                PageWords(len(found) + 1, tuple(_misread(words(text), noise.misread, rng)))
            )
    return found


def _word(script: str, rng: random.Random) -> str:
    if script == "han":
        return "".join(chr(HAN_FIRST + rng.randrange(HAN_SPAN)) for _ in range(rng.randint(1, 2)))
    letters = LATIN if script == "latin" else CYRILLIC
    return "".join(rng.choice(letters) for _ in range(rng.randint(2, 11)))


def _misread(found: list[str], rate: float, rng: random.Random) -> list[str]:
    out: list[str] = []
    for word in found:
        if rng.random() < rate:
            index = rng.randrange(len(word))
            replacement = chr(ord(word[index]) + 1)
            word = word[:index] + replacement + word[index + 1 :]
        out.append(word)
    return out


def _unspaced(vocab: list[str]) -> bool:
    return bool(vocab) and all(HAN_FIRST <= ord(word[0]) < HAN_FIRST + HAN_SPAN for word in vocab)
