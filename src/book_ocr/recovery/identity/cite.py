"""The citation, the extended name of one document, and the vault folder name.

The citation is a fixed author-date form: `<creators> (<year>). <title>: <subtitle> (<n> ed.).
<publisher>. ISBN <13 digits>.` Every element the evidence lacks is left out. Names, titles,
and the publisher keep the book's own script; the connecting words are always English.
"""

import re

from anyascii import anyascii

from book_ocr.contracts.identity import Bibliographic, Creator, TextKey
from book_ocr.recovery.identity.constants import CHECKSUM_CHARS, TITLE_FOLDER_CHARS
from book_ocr.recovery.identity.words import is_unspaced

LANGUAGE_NAMES = {
    "de": "German",
    "en": "English",
    "es": "Spanish",
    "fr": "French",
    "it": "Italian",
    "ja": "Japanese",
    "pl": "Polish",
    "pt": "Portuguese",
    "ru": "Russian",
    "uk": "Ukrainian",
    "zh": "Chinese",
}
_ORDINAL_SUFFIX = {1: "st", 2: "nd", 3: "rd"}
_NOT_SLUG = re.compile(r"[^a-z0-9]+")
_ENDS_SENTENCE = (".", "?", "!")
_MANY_CREATORS = 3
UNTITLED = "Untitled book"


def citation(bib: Bibliographic, key: TextKey, first_heading: str, checksum: str) -> str:
    """The citation of a result with these fields, text key, first heading, and scan."""
    if bib.title is None and not bib.creators and bib.primary_isbn is None:
        return _unidentified(bib.language, key, first_heading, checksum)
    parts: list[str] = []
    title = _title(bib)
    if bib.creators:
        parts.append(_sentence(_creators(bib.creators)))
        parts.append(f"({bib.year.normalized if bib.year else 'n.d.'}).")
        parts.append(_sentence(title))
    else:
        parts.append(_sentence(title))
        if bib.year is not None:
            parts.append(f"({bib.year.normalized}).")
    if bib.publisher is not None:
        parts.append(_sentence(bib.publisher.value))
    if bib.primary_isbn is not None:
        parts.append(f"ISBN {bib.primary_isbn}.")
    thin = bib.primary_isbn is None and not (bib.creators and bib.year is not None)
    if thin:
        parts.append(_key_or_scan(key, checksum))
    return " ".join(parts)


def extended_name(
    name: str,
    cited: str,
    printed: tuple[str | None, str | None],
    pdf: tuple[int, int],
    part: tuple[int, int] | None = None,
) -> str:
    """`<name> (part i of n). In: <citation> Pages <printed> (PDF <pdf>).`"""
    label = name.strip() or "Untitled section"
    if part is not None and part[1] > 1:
        label = f"{label} (part {part[0]} of {part[1]})"
    return f"{_sentence(label)} In: {cited} {_pages(printed, pdf)}"


def folder_name(bib: Bibliographic, pdf_name: str, checksum: str) -> str:
    """The vault folder: title words, edition, first creator, year; else PDF name and checksum."""
    if bib.title is None:
        stem = pdf_name[:-4] if pdf_name.lower().endswith(".pdf") else pdf_name
        return "-".join(part for part in (ascii_slug(stem) or "book", checksum) if part)
    title = ascii_slug(bib.title.value)
    if len(title) > TITLE_FOLDER_CHARS:
        title = title[:TITLE_FOLDER_CHARS].rsplit("-", 1)[0]
    parts = [title or "untitled"]
    if bib.edition is not None and bib.edition.normalized.isdigit():
        parts.append(f"ed{bib.edition.normalized}")
    if bib.creators:
        parts.append(ascii_slug(bib.creators[0].family))
    if bib.year is not None:
        parts.append(bib.year.normalized)
    return "-".join(part for part in parts if part)


def ascii_slug(text: str) -> str:
    """Transliterated, lowercased, every run of other characters one hyphen. Each character of
    a script written without spaces is its own syllable."""
    spaced = "".join(f" {char} " if is_unspaced(char) else char for char in text)
    return _NOT_SLUG.sub("-", anyascii(spaced).lower()).strip("-")


def ordinal(number: int) -> str:
    """The English ordinal of an edition number: 1st, 2nd, 3rd, 4th, 11th, 21st."""
    suffix = "th" if 10 <= number % 100 <= 20 else _ORDINAL_SUFFIX.get(number % 10, "th")
    return f"{number}{suffix}"


def scan_checksum(source_sha256: str) -> str:
    """The short scan checksum the citation and folder names use."""
    return source_sha256[:CHECKSUM_CHARS]


def _unidentified(language: str, key: TextKey, heading: str, checksum: str) -> str:
    name = LANGUAGE_NAMES.get(language.split("-", 1)[0])
    text = f"Unidentified {name} text" if name else "Unidentified text"
    if heading:
        text += f', from "{heading}"'
    return f"{text} {_key_or_scan(key, checksum)}"


def _key_or_scan(key: TextKey, checksum: str) -> str:
    if key.tokens:
        return f"[text key {' '.join(token.token for token in key.tokens)}]."
    return f"[scan {checksum}]."


def _title(bib: Bibliographic) -> str:
    """The title, subtitle, and edition; `Untitled book` stands in the title's place."""
    text = UNTITLED
    if bib.title is not None:
        text = bib.title.value
        if bib.subtitle is not None:
            text = f"{text.rstrip(':')}: {bib.subtitle.value}"
    if bib.edition is not None:
        statement = bib.edition.normalized
        text += f" ({ordinal(int(statement))} ed.)" if statement.isdigit() else f" ({statement})"
    return text


def _creators(creators: list[Creator]) -> str:
    names = [_creator(creator) for creator in creators]
    if len(names) >= _MANY_CREATORS:
        text = f"{names[0]}, et al."
    elif len(names) == 2:
        text = f"{names[0]}, & {names[1]}"
    else:
        text = names[0]
    editors = [creator for creator in creators if creator.role == "editor"]
    if editors and len(editors) == len(creators):
        text = f"{_sentence(text)} ({'Eds.' if len(creators) > 1 else 'Ed.'})"
    return text


def _creator(creator: Creator) -> str:
    if creator.role == "organization" or not creator.given:
        return creator.name if creator.role == "organization" else creator.family
    if not _cased(creator.family):
        return creator.name
    return f"{creator.family}, {_initials(creator.given)}"


def _initials(given: str) -> str:
    out: list[str] = []
    for name in given.split():
        parts = [part for part in name.split("-") if part]
        out.append("-".join(f"{part[0]}." for part in parts))
    return " ".join(out)


def _cased(text: str) -> bool:
    return any(char.isupper() or char.islower() for char in text)


def _sentence(text: str) -> str:
    text = text.strip()
    return text if text.endswith(_ENDS_SENTENCE) else f"{text}."


def _pages(printed: tuple[str | None, str | None], pdf: tuple[int, int]) -> str:
    first, last = printed
    pdf_text = f"{pdf[0]}" if pdf[0] == pdf[1] else f"{pdf[0]}-{pdf[1]}"
    if first is None:
        return f"PDF {'page' if pdf[0] == pdf[1] else 'pages'} {pdf_text}."
    if last is None or last == first:
        return f"Page {first} (PDF {pdf_text})."
    return f"Pages {first}-{last} (PDF {pdf_text})."
