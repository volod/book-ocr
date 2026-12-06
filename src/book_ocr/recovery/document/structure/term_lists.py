"""Titles of printed term lists, shared by structure and ontology."""

from typing import Literal

from book_ocr.recovery.document.structure.text import clean_title

TermListRole = Literal["acronyms", "symbols", "nomenclature"]

_TITLES: dict[str, TermListRole] = {
    "acronyms": "acronyms",
    "abbreviations": "acronyms",
    "acronyms and abbreviations": "acronyms",
    "abbreviations and acronyms": "acronyms",
    "symbols": "symbols",
    "symbols and units": "symbols",
    "notation": "symbols",
    "nomenclature": "nomenclature",
    "acronyms and symbols": "nomenclature",
    "symbols and acronyms": "nomenclature",
    "abbreviations and symbols": "nomenclature",
}


def term_list_role(title: str) -> TermListRole | None:
    return _TITLES.get(clean_title(title).casefold().removeprefix("list of "))
