"""Which index lines are headings when recognition kept no indent.

An index whose headings are capitalized and whose sub-entries are not shows its levels by case.
A capitalized sub-entry -- a proper name, an acronym, a phrase the book capitalizes -- breaks
that rule, but not the other one every index keeps: its headings run in alphabetical order. A
capitalized line is a heading when it lies on the longest alphabetical run of capitalized lines.

A book and this reader may order the words after the first differently: ``Attitude
(psychological)`` before ``Attitude control``, ``Payload, of a space mission`` after ``Payload
Processing Facility``. So a capitalized line off the run is still a heading when its first word
is the first word of the run heading before or after it. A layout engine that reads a column out
of order moves a heading out of its place, but not out of its letter: a capitalized line off the
run that prints no pages and opens a run of lowercase sub-entries is a heading when it opens
with the letter of the run heading before or after it. Any other capitalized line off the run
sits under the heading before it. No line sits under a heading across a letter heading
(``## D``, ``## -E-``); a running ``# Index`` title is not one.
"""

import re
from bisect import bisect_left, bisect_right

from book_ocr.knowledge.ontology.claims import unmarked
from book_ocr.recovery.publication.citations.index_segments import index_segments

# Case marks a heading when at least this share of index lines open with a capital, and fewer
# than ``INDENT_SHARE`` of them kept an indent.
CAPITAL_HEADING_SHARE = 0.3
INDENT_SHARE = 0.05
_SORT_DROP = re.compile(r"[^0-9a-z ]")
# A letter section's heading: one letter or digit, set between dashes or spaces.
_LETTER_HEADING = re.compile(r"^\s{0,3}#{1,6}\s+[-\u2013\u2014\s]*[^\W_][-\u2013\u2014\s]*$")
_NAME_WORD = r"[^\W\d_]+(?:[-'\u2019][^\W\d_]+)*\.?"
_NAME_PARTICLE = r"(?:(?i:da|de|del|der|di|la|le|van|von)\s+){0,3}"
_INVERTED_NAME = re.compile(
    rf"{_NAME_PARTICLE}({_NAME_WORD}),\s+({_NAME_WORD}(?:\s+{_NAME_WORD}){{0,2}})$"
)


def inverted_name(label: str) -> bool:
    """The index's surname-first convention, including initials and hyphenated names."""
    match = _INVERTED_NAME.fullmatch(label)
    if match is None:
        return False
    surname, given = match.groups()
    return (
        surname[0].isupper()
        and all(_given_word(word) for word in given.split())
        and any(char.islower() for char in surname + given)
    )


def _given_word(word: str) -> bool:
    return word[0].isupper() and (
        len(word.rstrip(".")) == 1 or any(char.islower() for char in word)
    )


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


def letter_headings(text: str) -> list[int]:
    """Where each letter section's heading line starts in ``text``."""
    return [offset for offset, body in index_segments(text) if _LETTER_HEADING.match(body)]


def case_headings(terms: list[str], paged: list[bool]) -> set[int]:
    """Indexes of the capitalized terms on the longest alphabetical run of capitalized terms,
    and of those off it that a heading beside them shows to be headings. ``paged`` says which
    terms print pages."""
    positions = [index for index, term in enumerate(terms) if first_letter(term).isupper()]
    keys = [sort_key(terms[index]) for index in positions]
    run = [positions[index] for index in _longest_run(keys)]
    heads = set(run)
    for index in positions:
        if index in heads:
            continue
        slot = bisect_left(run, index)
        beside = [terms[head] for head in run[max(slot - 1, 0) : slot + 1]]
        if _shown_by(beside, terms, paged, index):
            heads.add(index)
    return heads


def _shown_by(beside: list[str], terms: list[str], paged: list[bool], index: int) -> bool:
    """The run headings beside a line off the run show it is a heading too."""
    word = _first_word(terms[index])
    if word and word in {_first_word(head) for head in beside}:
        return True
    if paged[index] or not _opens_sub_entries(terms, index):
        return False
    letter = terms[index].lstrip()[:1].casefold()
    return letter in {first_letter(head).casefold() for head in beside}


def _opens_sub_entries(terms: list[str], index: int) -> bool:
    return index + 1 < len(terms) and first_letter(terms[index + 1]).islower()


def _first_word(term: str) -> str:
    words = sort_key(term).split()
    return words[0] if words else ""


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
