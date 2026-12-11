"""ISBNs on the front and back matter: read, checksum-checked, converted to 13 digits.

A candidate is a run of digits (and an ISBN-10's final X) with optional hyphens or spaces,
either after an `ISBN` label or printed as a 978/979 barcode number. A candidate whose checksum
fails is a misreading and is rejected with its page. The primary ISBN is the smallest valid
ISBN-13 on the copyright page, else on any candidate page.
"""

import re
from dataclasses import dataclass

from book_ocr.contracts.identity import Evidence, FieldValue, RejectedCandidate
from book_ocr.recovery.identity.fields.pages import FieldPage

_LABEL = re.compile(r"\bISBN(?:[- ]?1[03])?\s*:?\s*", re.IGNORECASE)
_BARCODE = re.compile(r"(?<![\d-])(97[89](?:[ \u2010-\u2015-]?\d){10})(?![\d-])")
_SEPARATORS = re.compile(r"[ \u2010-\u2015-]")
ISBN10_LENGTH = 10
ISBN13_LENGTH = 13
ISBN13_PREFIX = "978"


@dataclass(frozen=True, slots=True)
class IsbnRead:
    values: list[FieldValue]
    primary: str | None
    rejected: list[RejectedCandidate]


def read_isbns(pages: list[FieldPage], copyright_pages: set[int]) -> IsbnRead:
    """Every valid ISBN on the pages, the primary one, and the candidates that failed."""
    found: dict[str, list[Evidence]] = {}
    printed: dict[str, str] = {}
    rejected: list[RejectedCandidate] = []
    for page in pages:
        for raw in _candidates(page.text):
            evidence = page.evidence(raw)
            normalized = to_isbn13(raw)
            if normalized is None:
                rejected.append(
                    RejectedCandidate(
                        field="isbn",
                        value=raw,
                        reason="checksum fails: a misread digit",
                        evidence=[evidence],
                    )
                )
                continue
            found.setdefault(normalized, []).append(evidence)
            printed.setdefault(normalized, raw)
    values = [
        FieldValue(value=printed[isbn], normalized=isbn, provenance="rule", evidence=found[isbn])
        for isbn in sorted(found)
    ]
    on_copyright = sorted(
        isbn
        for isbn, evidence in found.items()
        if any(e.pdf_page in copyright_pages for e in evidence)
    )
    primary = on_copyright[0] if on_copyright else min(found, default=None)
    return IsbnRead(values, primary, rejected)


def to_isbn13(raw: str) -> str | None:
    """The 13-digit form of a printed ISBN, or None when its checksum fails."""
    digits = _SEPARATORS.sub("", raw).upper()
    if len(digits) == ISBN10_LENGTH and _valid10(digits):
        body = ISBN13_PREFIX + digits[:9]
        return body + _check13(body)
    if len(digits) == ISBN13_LENGTH and digits.isdigit() and _check13(digits[:12]) == digits[12]:
        return digits
    return None


def isbns_in(text: str) -> set[str]:
    """The 13-digit form of every checksum-valid ISBN the text prints."""
    return {isbn for raw in _candidates(text) if (isbn := to_isbn13(raw)) is not None}


def _candidates(text: str) -> list[str]:
    seen: list[str] = []
    labeled = [_take(text, match.end()) for match in _LABEL.finditer(text)]
    barcodes = [match.group(1) for match in _BARCODE.finditer(text)]
    for raw in labeled + barcodes:
        if raw and raw not in seen:
            seen.append(raw)
    return seen


def _take(text: str, start: int) -> str:
    """The printed ISBN after a label: digits and separators up to 13 digits, or 10 digits
    followed by anything but a digit, so two ISBNs printed side by side stay apart."""
    digits = 0
    end = start
    for index in range(start, len(text)):
        char = text[index]
        if char.isdigit() or (char in "Xx" and digits == ISBN10_LENGTH - 1):
            digits += 1
            end = index + 1
            if digits == ISBN13_LENGTH:
                break
        elif _stops(char, digits, text[start:end]):
            break
    raw = text[start:end].strip(" -")
    return raw if len(_SEPARATORS.sub("", raw)) in (ISBN10_LENGTH, ISBN13_LENGTH) else ""


def _stops(char: str, digits: int, taken: str) -> bool:
    if _SEPARATORS.fullmatch(char) is None or digits == 0:
        return True
    return digits == ISBN10_LENGTH and not taken.startswith(ISBN13_PREFIX[:2])


def _valid10(digits: str) -> bool:
    if not digits[:9].isdigit() or not (digits[9].isdigit() or digits[9] == "X"):
        return False
    total = sum((10 - i) * int(char) for i, char in enumerate(digits[:9]))
    total += 10 if digits[9] == "X" else int(digits[9])
    return total % 11 == 0


def _check13(body: str) -> str:
    total = sum(int(char) * (3 if i % 2 else 1) for i, char in enumerate(body))
    return str((10 - total % 10) % 10)
