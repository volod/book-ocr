"""Join a passage that stops mid-sentence to the passage that finishes it.

The search from an open passage skips page furniture and the items that only
interrupt the text: a figure, a table, an aside, a footnote, the index line. It
stops at a heading, a formula, a list, or a marker. A passage on the next page
continues the last passage of its page. The tail must open with a lowercase
letter, or a number running into a lowercase word, and not with a numbered
entry (``4.``, ``(2)``) or a lone cut letter. Both seam lines must read as prose.

A column turn jumps the left edge without dropping the top and leaves the foot
of one column for the head of the next, lined up with the text below it; a page
turn does the same across the page break. A word broken by a hyphen, whose
lowercase tail opens the next fragment well up the next column or on the next
page, skips only the foot test. An interruption sits between the two fragments.
Unread ink between the fragments, or a footnote between two lines of one column,
stops the join. A vertical gap in one column with nothing between is a printed
paragraph break and never joins.

A join needs paragraph regions on both sides. On a page of OCR lines a figure's
labels and a garbled column head read like text, so the evidence does not
support the join: both passages stay apart and the open one is flagged, as is
any other candidate whose tail does not open as a continuation. The skipped
items of a join follow the joined passage, in their printed order.
"""

import re
from dataclasses import replace

from book_ocr.flow.constants import BROKEN_WORD_RISE, JOIN_UNCLEAR
from book_ocr.flow.geometry import PageText, between
from book_ocr.flow.lines import column_turn, hyphenated, is_open, prose
from book_ocr.flow.types import FlowBlock, FlowItem

# Items a passage may run past. A lone caption is passed but makes the join unclear.
_INTERRUPTERS = frozenset({"figure", "table", "aside", "footnote", "furniture"})
_UNCLEAR_INTERRUPTERS = frozenset({"caption"})
# A list entry often ends without a full stop, so only a passage starts a join.
_JOINABLE = frozenset({"passage"})
# A numbered entry, such as ``4. The`` or ``(2) the``, starts a new item even after an open one.
_ENUMERATOR = re.compile(r"^\(?\d{1,3}[.)]\s")
# A lone letter other than ``a`` opening the tail is a word the scan's edge cut, such as
# ``n invention`` for ``An invention``: not a continuation.
_CUT_LETTER = re.compile(r"^(?!a\s)[a-z]\s")
# A tail that opens with a number continues only into a lowercase word: ``715.2 days``, not a
# heading number such as ``105 Parking``.
_DIGIT_TAIL = re.compile(r"^[\d.,]+\s+[a-z]")


def join_passages(
    blocks: list[FlowBlock], items: list[FlowItem], turned: frozenset[int] = frozenset()
) -> list[FlowItem]:
    """The flow with every confident join made and every unclear one flagged.

    A page in ``turned`` was scanned upside down or sideways: its boxes are not in
    reading frame, so no join starts or ends there.
    """
    page_text = PageText(blocks, turned)
    out: list[FlowItem] = []
    consumed: set[int] = set()
    for index, item in enumerate(items):
        if index in consumed:
            continue
        if item.kind not in _JOINABLE:
            out.append(item)
            continue
        joined, trailing = _chain(blocks, items, index, consumed, page_text)
        out.append(joined)
        out.extend(items[skipped] for skipped in trailing)
    return out


def _chain(
    blocks: list[FlowBlock],
    items: list[FlowItem],
    index: int,
    consumed: set[int],
    page_text: PageText,
) -> tuple[FlowItem, list[int]]:
    current = items[index]
    cursor = index
    trailing: list[int] = []
    while is_open(blocks[current.members[-1]].text):
        found = _candidate(items, cursor)
        if found is None:
            break
        target, skipped, unclear = found
        kind = _join_kind(blocks, (current, items[target]), skipped, items, page_text)
        if kind is None:
            break
        seam_head, seam_tail = blocks[current.members[-1]], blocks[items[target].members[0]]
        supported = page_text.regions(seam_head) and page_text.regions(seam_tail)
        if unclear or not supported or not _continues_text(seam_tail.text):
            current = replace(current, flags=(*current.flags, JOIN_UNCLEAR))
            break
        tail = items[target]
        current = replace(
            current,
            runs=_runs(current, tail),
            joins=(*current.joins, kind, *tail.joins),
            flags=(*current.flags, *tail.flags),
        )
        trailing.extend(skipped)
        consumed.update((*skipped, target))
        cursor = target
    return current, trailing


def _candidate(items: list[FlowItem], cursor: int) -> tuple[int, list[int], bool] | None:
    skipped: list[int] = []
    unclear = False
    for index in range(cursor + 1, len(items)):
        kind = items[index].kind
        if kind == "passage":
            return index, skipped, unclear
        if kind in _UNCLEAR_INTERRUPTERS:
            unclear = True
        elif kind not in _INTERRUPTERS:
            return None
        skipped.append(index)
    return None


def _join_kind(
    blocks: list[FlowBlock],
    pair: tuple[FlowItem, FlowItem],
    skipped: list[int],
    items: list[FlowItem],
    page_text: PageText,
) -> str | None:
    """How the tail continues the head, or None when the page says it does not."""
    head_index, tail_index = pair[0].members[-1], pair[1].members[0]
    last, first = blocks[head_index], blocks[tail_index]
    if not (prose(last.text) and prose(first.text)):
        return None
    page = first.pdf_page != last.pdf_page
    if page and first.pdf_page != last.pdf_page + 1:
        return None
    if page_text.turned(last) or page_text.turned(first):
        return None
    turn = page or column_turn(last, first)
    inside = _inside(blocks, skipped, items, (last, first), turn)
    if _blocked(inside, turn):
        return None
    if turn and not _turns(page_text, (head_index, tail_index), _broken_word(last, first)):
        return None
    if page:
        return "page"
    # On a page of OCR lines, a figure's labels are read as lines too: no interruption.
    if inside and page_text.regions(last):
        return "interruption"
    # A vertical gap in one column, with nothing between, is the printed paragraph break.
    return "column" if turn else None


def _blocked(inside: list[tuple[str, FlowBlock]], turn: bool) -> bool:
    """Something between the fragments may hold the joining words.

    Unread ink may hold them, and a footnote prints at a column's foot: one between two
    lines of one column is a misread line.
    """
    if any(kind == "aside" and not block.text.strip() for kind, block in inside):
        return True
    return not turn and any(kind == "footnote" for kind, _block in inside)


def _inside(
    blocks: list[FlowBlock],
    skipped: list[int],
    items: list[FlowItem],
    ends: tuple[FlowBlock, FlowBlock],
    turn: bool,
) -> list[tuple[str, FlowBlock]]:
    """The skipped blocks that sit between the two fragments, with their item kinds."""
    return [
        (items[index].kind, blocks[member])
        for index in skipped
        if items[index].kind != "furniture"
        for member in items[index].members
        if between(blocks[member], ends[0], ends[1], turn)
    ]


def _broken_word(last: FlowBlock, first: FlowBlock) -> bool:
    """A hyphen at the column or page edge whose lowercase tail opens the next fragment."""
    opening = first.text.lstrip()
    if not (hyphenated(last.text) and opening and opening[0].islower()):
        return False
    if first.pdf_page != last.pdf_page:
        return True
    assert last.box is not None and first.box is not None
    height = max(last.box[3] - last.box[1], 1.0)
    return first.box[1] < last.box[1] - height * BROKEN_WORD_RISE


def _turns(page_text: PageText, ends: tuple[int, int], broken: bool) -> bool:
    """A real turn leaves a column's foot for the next column's head.

    A broken word may leave a column above its footnote, so it skips the foot test only.
    """
    foot = broken or page_text.foot(ends[0])
    return foot and page_text.head(ends[1]) and page_text.aligned(ends[1])


def _runs(head: FlowItem, tail: FlowItem) -> tuple[tuple[int, ...], ...]:
    """A passage keeps one run per fragment. A list entry's tail stays inside that entry."""
    if head.kind == "list":
        return (*head.runs[:-1], head.runs[-1] + tail.members)
    return head.runs + tail.runs


def _continues_text(text: str) -> bool:
    stripped = text.lstrip()
    if _ENUMERATOR.match(stripped) or _CUT_LETTER.match(stripped):
        return False
    if stripped[:1].isdigit() and not _DIGIT_TAIL.match(stripped):
        return False
    return bool(stripped) and (stripped[0].islower() or stripped[0].isdigit())
