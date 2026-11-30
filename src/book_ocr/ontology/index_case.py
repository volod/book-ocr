"""Which index lines are headings when recognition kept no indent.

An index whose headings are capitalized and whose sub-entries are not shows its levels by case.
A capitalized sub-entry -- a proper name, an acronym, a phrase the book capitalizes -- breaks
that rule, but not the other one every index keeps: its headings run in alphabetical order. A
capitalized line is a heading when it lies on the longest alphabetical run of capitalized lines;
one that falls out of that run sits under the heading before it.
"""

import re
from bisect import bisect_right

from book_ocr.ontology.claims import unmarked

# Case marks a heading when at least this share of index lines open with a capital, and fewer
# than ``INDENT_SHARE`` of them kept an indent.
CAPITAL_HEADING_SHARE = 0.3
INDENT_SHARE = 0.05
_SORT_DROP = re.compile(r"[^0-9a-z ]")


def first_letter(text: str) -> str:
    match = re.search(r"[^\W\d_]", unmarked(text))
    return match.group() if match else ""


def by_case(terms: list[str], indented: int) -> bool:
    """True when the index shows its levels by case rather than by indent."""
    if indented >= INDENT_SHARE * max(len(terms), 1):
        return False
    firsts = [letter for term in terms if (letter := first_letter(term))]
    upper = sum(letter.isupper() for letter in firsts)
    return bool(firsts) and CAPITAL_HEADING_SHARE <= upper / len(firsts) < 1.0


def case_headings(terms: list[str]) -> set[int]:
    """Indexes of the capitalized terms on the longest alphabetical run of capitalized terms."""
    positions = [index for index, term in enumerate(terms) if first_letter(term).isupper()]
    keys = [sort_key(terms[index]) for index in positions]
    return {positions[index] for index in _longest_run(keys)}


def sort_key(term: str) -> str:
    """Letter-by-letter order: case folded, only letters, digits, and spaces kept."""
    return " ".join(_SORT_DROP.sub("", unmarked(term).casefold()).split())


def _longest_run(keys: list[str]) -> list[int]:
    """The positions of one longest non-decreasing subsequence of ``keys``."""
    tails: list[str] = []
    ends: list[int] = []
    previous: list[int] = [-1] * len(keys)
    for index, key in enumerate(keys):
        slot = bisect_right(tails, key)
        if slot > 0:
            previous[index] = ends[slot - 1]
        if slot == len(tails):
            tails.append(key)
            ends.append(index)
        else:
            tails[slot] = key
            ends[slot] = index
    run: list[int] = []
    cursor = ends[-1] if ends else -1
    while cursor >= 0:
        run.append(cursor)
        cursor = previous[cursor]
    return run[::-1]
