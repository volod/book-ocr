"""The copyright page, the edition's year, and the edition statement.

The copyright page is a candidate page with a copyright sign, `(c)`, the word `copyright`, a
rights statement in one of the covered languages, or an ISBN. The year is the latest year a
copyright mark introduces there. The edition number comes from an edition statement matched by
a small per-language table: English, Ukrainian, Russian, German, French, Spanish, Italian,
Polish, and Portuguese, on a line of at most MAX_STATEMENT_WORDS words.
"""

import re
from dataclasses import dataclass
from datetime import UTC, datetime

from book_ocr.contracts.identity import FieldValue
from book_ocr.recovery.identity.fields.pages import FieldPage

EARLIEST_YEAR = 1450
# An edition statement is a line of its own: a longer line is prose that mentions an edition.
MAX_STATEMENT_WORDS = 16
_RIGHTS = re.compile(
    r"(\u00a9|\(c\)|copyright|all rights reserved|\u0443\u0441\u0456 \u043f\u0440\u0430\u0432\u0430 \u0437\u0430\u0445\u0438\u0449\u0435\u043d\u0456|\u0432\u0441\u0456 \u043f\u0440\u0430\u0432\u0430 \u0437\u0430\u0445\u0438\u0449\u0435\u043d\u0456|"
    r"\u0432\u0441\u0435 \u043f\u0440\u0430\u0432\u0430 \u0437\u0430\u0449\u0438\u0449\u0435\u043d\u044b|alle rechte vorbehalten|tous droits r\u00e9serv\u00e9s|"
    r"todos los derechos reservados|tutti i diritti riservati|wszelkie prawa zastrze\u017cone|"
    r"todos os direitos reservados|\bisbn\b)",
    re.IGNORECASE,
)
_COPYRIGHT_YEAR = re.compile(
    r"(?:\u00a9|\(c\)|copyright)[^0-9]{0,40}?"
    r"((?:1[4-9]|20)\d\d(?:\s*[,\u2013-]\s*(?:1[4-9]|20)\d\d)*)",
    re.IGNORECASE,
)
_YEAR = re.compile(r"(?:1[4-9]|20)\d\d")
_EDITION_REFERENCE = re.compile(r"\s+of\b", re.IGNORECASE)
_WORD_NUMBERS = {
    "first": 1,
    "second": 2,
    "third": 3,
    "fourth": 4,
    "fifth": 5,
    "sixth": 6,
    "seventh": 7,
    "eighth": 8,
    "ninth": 9,
    "tenth": 10,
    "\u043f\u0435\u0440\u0448\u0435": 1,
    "\u0434\u0440\u0443\u0433\u0435": 2,
    "\u0442\u0440\u0435\u0442\u0454": 3,
    "\u0447\u0435\u0442\u0432\u0435\u0440\u0442\u0435": 4,
    "\u043f'\u044f\u0442\u0435": 5,
    "\u043f\u0435\u0440\u0432\u043e\u0435": 1,
    "\u0432\u0442\u043e\u0440\u043e\u0435": 2,
    "\u0442\u0440\u0435\u0442\u044c\u0435": 3,
    "\u0447\u0435\u0442\u0432\u0435\u0440\u0442\u043e\u0435": 4,
    "\u043f\u044f\u0442\u043e\u0435": 5,
    "erste": 1,
    "zweite": 2,
    "dritte": 3,
    "vierte": 4,
    "f\u00fcnfte": 5,
    "premi\u00e8re": 1,
    "deuxi\u00e8me": 2,
    "seconde": 2,
    "troisi\u00e8me": 3,
    "quatri\u00e8me": 4,
    "primera": 1,
    "segunda": 2,
    "tercera": 3,
    "cuarta": 4,
    "quinta": 5,
    "prima": 1,
    "seconda": 2,
    "terza": 3,
    "quarta": 4,
    "pierwsze": 1,
    "drugie": 2,
    "trzecie": 3,
    "czwarte": 4,
    "primeira": 1,
    "terceira": 3,
}
_NUMBER = r"(\d{1,2})"
_WORD = r"([^\W\d_][\w']*)"
# (pattern, which group holds the number or ordinal word)
_EDITION_PATTERNS: tuple[re.Pattern[str], ...] = tuple(
    re.compile(pattern, re.IGNORECASE)
    for pattern in (
        _NUMBER + r"(?:st|nd|rd|th)?\s+(?:edition|ed\.)",
        _WORD + r"\s+edition",
        _NUMBER
        + r"-?(?:\u0433\u0435|\u0442\u0454|\u0448\u0435|\u0442\u0435|\u0435|\u0454)?\s+(?:\u0432\u0438\u0434\u0430\u043d\u043d\u044f|\u0432\u0438\u0434\.)",
        _WORD + r"\s+\u0432\u0438\u0434\u0430\u043d\u043d\u044f",
        _NUMBER
        + r"-?(?:\u0435)?\s+(?:\u0438\u0437\u0434\u0430\u043d\u0438\u0435|\u0438\u0437\u0434\.)",
        _WORD + r"\s+\u0438\u0437\u0434\u0430\u043d\u0438\u0435",
        _NUMBER + r"\.\s*(?:auflage|aufl\.)",
        _WORD + r"\s+auflage",
        _NUMBER + r"(?:e|\u00e8me|re|er)\s+\u00e9dition",
        _WORD + r"\s+\u00e9dition",
        _NUMBER + r"(?:a|\u00aa|\u00ba)?\s+(?:edici\u00f3n|edizione|edi\u00e7\u00e3o)",
        _WORD + r"\s+(?:edici\u00f3n|edizione|edi\u00e7\u00e3o)",
        r"wydanie\s+" + _NUMBER,
        r"wydanie\s+" + _WORD,
        _NUMBER + r"\.?\s*wyd\.",
    )
)


@dataclass(frozen=True, slots=True)
class DatesRead:
    year: FieldValue | None
    edition: FieldValue | None
    copyright_pages: set[int]


def read_dates(pages: list[FieldPage]) -> DatesRead:
    """The copyright pages, the edition's year, and the edition number."""
    rights = {page.pdf_page for page in pages if _RIGHTS.search(page.text)}
    year = _year([page for page in pages if page.pdf_page in rights])
    edition = _edition([page for page in pages if page.front or page.pdf_page in rights])
    return DatesRead(year, edition, rights)


def edition_number(statement: str) -> int | None:
    """The edition number an edition statement gives, or None."""
    for pattern in _EDITION_PATTERNS:
        match = pattern.search(statement)
        if match is None:
            continue
        value = match.group(1)
        number = int(value) if value.isdigit() else _WORD_NUMBERS.get(value.casefold())
        if number is not None and number > 0:
            return number
    return None


def plausible_year(value: int) -> bool:
    """A year a printed book can carry: after printing began and not in the future."""
    return EARLIEST_YEAR <= value <= datetime.now(UTC).year + 1


def _year(pages: list[FieldPage]) -> FieldValue | None:
    best: tuple[int, FieldPage, str] | None = None
    for page in pages:
        for match in _COPYRIGHT_YEAR.finditer(page.text):
            for year in _YEAR.findall(match.group(1)):
                value = int(year)
                if plausible_year(value) and (best is None or value > best[0]):
                    best = (value, page, match.group(0))
    if best is None:
        return None
    value, page, quote = best
    return FieldValue(
        value=str(value), normalized=str(value), provenance="rule", evidence=[page.evidence(quote)]
    )


def _edition(pages: list[FieldPage]) -> FieldValue | None:
    for page in pages:
        for block in page.blocks:
            for pattern in _EDITION_PATTERNS:
                match = pattern.search(block.text)
                if match is None or not _statement(block.text, match):
                    continue
                number = edition_number(match.group(0))
                if number is None:
                    continue
                return FieldValue(
                    value=match.group(0),
                    normalized=str(number),
                    provenance="rule",
                    evidence=[page.evidence(match.group(0), block)],
                )
    return None


def _statement(text: str, match: re.Match[str]) -> bool:
    """Whether the match stands on a short line of its own, as an edition statement does, and
    not inside running prose such as a preface that mentions an earlier edition."""
    start = text.rfind("\n", 0, match.start()) + 1
    end = text.find("\n", match.end())
    end = len(text) if end < 0 else end
    return (
        len(text[start:end].split()) <= MAX_STATEMENT_WORDS
        and _EDITION_REFERENCE.match(text, match.end(), end) is None
    )
