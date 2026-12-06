"""A paragraph that crosses a note boundary: keep it whole, or link both halves.

The flow builder joins a passage that stops mid-sentence to the passage that
finishes it inside one section span. Between notes it cannot, so two rules
apply here. A length split never falls between an open passage and the
passage that continues it: the open passage moves into the next part, and the
figures and furniture between the two stay where they were.
Where a heading or a span boundary still lies between the two halves, the
open passage ends with a link to where it continues, and the continuation
opens with a link back.

An open passage, or a list entry, stops mid-sentence. Its continuation is the
next passage after it, past page furniture, figures, tables, asides, footnotes,
captions, and (across a note boundary) headings. It opens as the rest of a
sentence, with a printed citation (``Table 21-18 with ...``), or with the rest
of a capitalized name the open text ends in (``Isotropically`` then
``Radiated Power``) when no heading lies between, and starts on
the same PDF page or the next one. A list, a formula, or a marker in between
ends the search. An index never continues a passage: its entries end without
a full stop. A list entry whose bullet is followed by a figure or table number
(``- 19-8. Slewing ...``) is a caption whose label was misread as a bullet: it
is passed like a caption and never opens a cut.
"""

import re
from collections.abc import Sequence
from dataclasses import dataclass

from book_ocr.recovery.document.flow.lines import continues_text, is_open, prose
from book_ocr.recovery.document.flow.types import Cites, no_cites
from book_ocr.recovery.document.structure.folios.page_labels import PageLabels
from book_ocr.recovery.publication.vault.names import node_label
from book_ocr.recovery.publication.vault.types import Unit, VaultFile

# Flow kinds a passage runs past to reach its continuation, as the flow builder's joins do.
_PASSED = frozenset({"figure", "table", "aside", "footnote", "furniture", "caption"})
# A heading between the halves is passed only when it starts another note: then both are linked.
_HEADING = "heading"
_PASSAGE = "passage"
# A list entry often ends without a full stop, but one that stops mid-sentence still continues.
_HEADS = frozenset({_PASSAGE, "list"})
# A bullet, then a figure or table number: ``- 19-8. Slewing`` is a caption read as a list entry.
_CAPTION_REMNANT = re.compile(r"^\W*\d+[-.]\d+[.:]\s")
# The words of a tail read for an opening citation: ``Table 21-18``, ``Fig. 3-1``.
_CITATION_WORDS = 2

# Unit position: (note index, unit index).
Position = tuple[int, int]


@dataclass(frozen=True, slots=True)
class Cut:
    """An open passage in one note and its continuation in a later one."""

    head: Position
    tail: Position


def continues(
    head: Unit, tail: Unit, cites: Cites = no_cites, *, past_heading: bool = False
) -> bool:
    """``tail`` finishes the sentence ``head`` leaves open.

    Past a heading, a capitalized opening is the section's own first sentence, even
    after a capitalized word: a chapter outline ends in a title, and so does a byline.
    """
    if not (_open(head) and tail.flow == _PASSAGE):
        return False
    if tail.blocks == head.blocks:
        # Two length-split pieces of one paragraph.
        return True
    opening = (
        continues_text(tail.text)
        or _cites_first(tail.text, cites)
        or (not past_heading and _name_runs_on(head.text, tail.text))
    )
    if not (opening and prose(tail.text)):
        return False
    last, first = head.blocks[-1].pdf_page, tail.blocks[0].pdf_page
    return last <= first <= last + 1


def held_passages(current: Sequence[Unit], unit: Unit, cites: Cites = no_cites) -> list[int]:
    """The passages of ``current`` that must move with ``unit``, in order, or none.

    That is the open passage ``unit`` continues, and before it every open passage
    that the next one continues. The units passed between them stay where they are:
    the vault marks some figures as ornaments and the corpus does not, so those
    units can differ between the two, and the passages cannot.
    """
    held: list[int] = []
    tail = unit
    index = len(current) - 1
    while index >= 0:
        candidate = current[index]
        if _passed(candidate):
            pass
        elif candidate.flow in _HEADS and continues(candidate, tail, cites):
            held.insert(0, index)
            tail = candidate
        else:
            break
        index -= 1
    return held


def note_cuts(
    notes: Sequence[Sequence[Unit]], joins: Sequence[bool], cites: Cites = no_cites
) -> list[Cut]:
    """Every open passage whose continuation opens in a later note.

    ``joins`` is false for a note whose passages never join, such as an index.
    """
    flat = [(note, index) for note, units in enumerate(notes) for index in range(len(units))]
    cuts: list[Cut] = []
    for at, (note, index) in enumerate(flat):
        if not joins[note] or not _open(notes[note][index]):
            continue
        tail = _forward(notes, flat, at, cites)
        if tail is not None and tail[0] != note and joins[tail[0]]:
            cuts.append(Cut((note, index), tail))
    return cuts


def cut_links(
    cuts: Sequence[Cut], files: Sequence[VaultFile], labels: PageLabels
) -> tuple[dict[Position, str], dict[Position, str]]:
    """The line after each open passage and the line before each continuation."""
    after: dict[Position, str] = {}
    before: dict[Position, str] = {}
    for cut in cuts:
        head_file, tail_file = files[cut.head[0]], files[cut.tail[0]]
        head_page = head_file.units[cut.head[1]].blocks[-1].pdf_page
        tail_page = tail_file.units[cut.tail[1]].blocks[0].pdf_page
        after[cut.head] = f"*Continues in* {_link(tail_file, tail_page, labels)}"
        before[cut.tail] = f"*Continued from* {_link(head_file, head_page, labels)}"
    return after, before


def _open(unit: Unit) -> bool:
    if _caption_remnant(unit):
        return False
    return unit.flow in _HEADS and is_open(unit.text) and prose(unit.text)


def _passed(unit: Unit) -> bool:
    return unit.flow in _PASSED or _caption_remnant(unit)


def _caption_remnant(unit: Unit) -> bool:
    return unit.flow == "list" and _CAPTION_REMNANT.match(unit.text) is not None


def _name_runs_on(head: str, tail: str) -> bool:
    """The open text ends in a capitalized word and the tail opens with one: one name."""
    ending, opening = head.split()[-1:], tail.split()[:1]
    return bool(ending and opening) and _capitalized(ending[0]) and _capitalized(opening[0])


def _capitalized(word: str) -> bool:
    return len(word) > 1 and word[0].isupper() and word[1:].isalpha() and word[1:].islower()


def _cites_first(text: str, cites: Cites) -> bool:
    """The text opens with a printed citation, as in ``Table 21-18 with a battery``."""
    return bool(cites(" ".join(text.split()[:_CITATION_WORDS])))


def _forward(
    notes: Sequence[Sequence[Unit]], flat: list[Position], at: int, cites: Cites
) -> Position | None:
    head_note, head_index = flat[at]
    head = notes[head_note][head_index]
    past_heading = False
    for note, index in flat[at + 1 :]:
        unit = notes[note][index]
        if unit.flow == _PASSAGE:
            found = continues(head, unit, cites, past_heading=past_heading)
            return (note, index) if found else None
        if unit.flow == _HEADING and note != head_note:
            past_heading = True
        elif not _passed(unit):
            return None
    return None


def _link(file: VaultFile, pdf_page: int, labels: PageLabels) -> str:
    anchor = file.page_anchors.get(pdf_page)
    target = f"{file.stem}.md#^{anchor}" if anchor else f"{file.stem}.md"
    return f"[{node_label(file.node)}, {labels.page(pdf_page)}]({target})"
