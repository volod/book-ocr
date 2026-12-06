"""Which body lines of one column are one run, and what a run's text says about its neighbours.

A line engine emits one block per line. Consecutive lines of one column join.
A finished region does not join the next block unless its text ends in a hyphen,
and on a page of paragraph regions every body block is finished.
A footnote, a list entry, and the column's Table/Fig/Eq index line start their
own run. Runs are the pieces the passage joins then connect across a column, a
page, or an interruption.
"""

import re
from statistics import median

from book_ocr.recovery.document.flow.constants import (
    CHAR_WIDTH_FRACTION,
    COLUMN_BREAK,
    EDGE_FRACTION,
    INDENT_FRACTION,
    LINE_STEP_BREAK,
    PROSE_LETTERS,
    PROSE_WORDS,
    REGION_PAGE_RATIO,
    TALL_REGION_RATIO,
)
from book_ocr.recovery.document.flow.types import FlowBlock

# A passage that ends in one of these finished its sentence or introduces what follows.
_CLOSED = (".", "?", "!", ":")
_SENTENCE = (".", "?", "!")
_TRAILING = "\"')}]\u201d\u2019"
_INDEX_LINE = re.compile(r"^\W*T?ables?\b.*\bFigs?\b.*\b[EB]qs?\b")
_BULLETS = ("\u2022", "\u25aa", "\u25e6", "\u25cf", "\u25a0", "\u2023", "- ", "\u2013 ")
_CAPTION_LINE = re.compile(r"^\W*(?:Figs?[.,]|Figure|Table)\s*[A-Z]?\d+[-.]\d+[.:]\s")
# The running index line, also where a layout engine folded it into a body region.
_INDEX_ECHO = re.compile(r"\bT?ables?\s+\S+\s*,?\s*Figs?[.,]?\s+\S+\s*,?\s*[EB]qs?[.,]?\s+[\w.\-]+")
# A block whose top sits this many pixels above the previous one went back up the page.
_RISE_PX = 4
# A numbered entry, such as ``4. The`` or ``(2) the``, starts a new item even after an open one.
_ENUMERATOR = re.compile(r"^\(?\d{1,3}[.)]\s")
# A lone letter other than ``a`` opening the tail is a word the scan's edge cut, such as
# ``n invention`` for ``An invention``: not a continuation.
_CUT_LETTER = re.compile(r"^(?!a\s)[a-z]\s")
# A tail that opens with a number continues only into a lowercase word: ``715.2 days``, not a
# heading number such as ``105 Parking``.
_DIGIT_TAIL = re.compile(r"^[\d.,]+\s+[a-z]")


def line_runs(blocks: list[FlowBlock], turned: frozenset[int] = frozenset()) -> list[list[int]]:
    """Indexes of body lines that read as one run. Anything else stands alone.

    On a ``turned`` page the boxes are not in reading frame, so the block below a finished
    region is not where its hyphenated word goes on: the region ends its run there.
    """
    regions = region_pages(blocks)
    runs: list[list[int]] = []
    for index, block in enumerate(blocks):
        if runs and _continues(blocks[runs[-1][-1]], block, regions, turned):
            runs[-1].append(index)
        else:
            runs.append([index])
    return runs


def region_pages(blocks: list[FlowBlock]) -> frozenset[int]:
    """Pages whose body blocks are paragraph regions rather than lines.

    A layout engine that returns whole paragraphs sets no ``paragraph`` flag when no
    line engine ran beside it. Its blocks are tall for their text, so a line step
    cannot tell one paragraph from the next; on such a page every body block is a
    finished region.
    """
    scores: dict[int, list[float]] = {}
    for block in blocks:
        score = _line_score(block)
        if block.role == "body" and score is not None:
            scores.setdefault(block.pdf_page, []).append(score)
    return frozenset(page for page, found in scores.items() if median(found) > REGION_PAGE_RATIO)


def column_break(prev: FlowBlock, nxt: FlowBlock) -> bool:
    """The left edge jumped by more than a column's share of the page."""
    if prev.box is None or nxt.box is None:
        return False
    return abs(prev.box[0] - nxt.box[0]) > prev.page_width * COLUMN_BREAK


def column_turn(prev: FlowBlock, nxt: FlowBlock) -> bool:
    """The reading went to another column: the left edge jumped and the top did not drop."""
    if not column_break(prev, nxt):
        return False
    assert prev.box is not None and nxt.box is not None
    return nxt.box[1] <= prev.box[1]


def is_open(text: str) -> bool:
    """The text stops mid-sentence: no full stop, question, exclamation, or colon."""
    stripped = text.rstrip().rstrip(_TRAILING)
    return bool(stripped) and not stripped.endswith(_CLOSED)


def continues_text(text: str) -> bool:
    """The text opens as the rest of a sentence: lowercase, or a number running into a word.

    A numbered entry (``4.``, ``(2)``), a heading number (``105 Parking``), and a lone
    letter the scan's edge cut (``n invention``) do not.
    """
    stripped = text.lstrip()
    if _ENUMERATOR.match(stripped) or _CUT_LETTER.match(stripped):
        return False
    if stripped[:1].isdigit() and not _DIGIT_TAIL.match(stripped):
        return False
    return bool(stripped) and (stripped[0].islower() or stripped[0].isdigit())


def ends_sentence(text: str) -> bool:
    """The text ends a sentence: a full stop, a question, or an exclamation."""
    return _sentence(text)


def hyphenated(text: str) -> bool:
    """The text ends in a hyphen the next run may finish."""
    return text.rstrip().endswith("-")


def footnote(text: str) -> bool:
    """A body line that opens with an asterisk is the page's footnote."""
    return text.lstrip().startswith("*")


def index_line(text: str) -> bool:
    """The column's running ``Table ... Fig. ... Eq. ...`` index line."""
    return _INDEX_LINE.match(text.strip()) is not None


def without_index_echo(text: str) -> str:
    """The text with any running ``Table ... Fig. ... Eq. ...`` index line taken out."""
    return _INDEX_ECHO.sub(" ", text)


def prose(text: str) -> bool:
    """A line that reads as running text: enough words, mostly letters."""
    stripped = text.strip()
    if len(stripped.split()) < PROSE_WORDS:
        return False
    letters = sum(1 for char in stripped if char.isalpha() or char.isspace())
    return letters >= PROSE_LETTERS * len(stripped)


def at_edge(block: FlowBlock) -> bool:
    """The box touches the page's left or right edge: scan noise, not a column."""
    if block.box is None:
        return False
    margin = block.page_width * EDGE_FRACTION
    return block.box[0] <= margin or block.box[2] >= block.page_width - margin


def caption_line(text: str) -> bool:
    """The line opens like a printed caption: ``Fig. 22-8.``, ``Table 9-1:``."""
    return _CAPTION_LINE.match(text) is not None


def bullet(text: str) -> bool:
    """A line that opens with a printed bullet starts a list entry."""
    return text.lstrip().startswith(_BULLETS)


def _line_score(block: FlowBlock) -> float | None:
    if block.box is None or not block.text.strip():
        return None
    width = block.box[2] - block.box[0]
    height = block.box[3] - block.box[1]
    if width <= 0:
        return None
    return len(block.text) * CHAR_WIDTH_FRACTION * height / width


def _continues(
    prev: FlowBlock, nxt: FlowBlock, regions: frozenset[int], turned: frozenset[int]
) -> bool:
    if prev.role != "body" or nxt.role != "body":
        return False
    score = _line_score(prev)
    tall = score is not None and score > TALL_REGION_RATIO and _sentence(prev.text)
    finished = prev.paragraph or prev.pdf_page in regions or tall
    if finished and (not hyphenated(prev.text) or prev.pdf_page in turned):
        return False
    if prev.pdf_page != nxt.pdf_page or prev.box is None or nxt.box is None:
        return False
    if column_break(prev, nxt) or _gap(prev, nxt) or _indent(prev, nxt):
        return False
    return not (footnote(nxt.text) or index_line(prev.text) or index_line(nxt.text)) and not (
        bullet(nxt.text)
    )


def _gap(prev: FlowBlock, nxt: FlowBlock) -> bool:
    assert prev.box is not None and nxt.box is not None
    height = max(prev.box[3] - prev.box[1], 1.0)
    if nxt.box[1] + _RISE_PX < prev.box[1]:
        return True
    return nxt.box[1] - prev.box[1] > height * LINE_STEP_BREAK


def _indent(prev: FlowBlock, nxt: FlowBlock) -> bool:
    assert prev.box is not None and nxt.box is not None
    if not _sentence(prev.text):
        return False
    height = max(prev.box[3] - prev.box[1], 1.0)
    return nxt.box[0] > prev.box[0] + height * INDENT_FRACTION


def _sentence(text: str) -> bool:
    stripped = text.rstrip().rstrip(_TRAILING)
    return bool(stripped) and stripped.endswith(_SENTENCE)
