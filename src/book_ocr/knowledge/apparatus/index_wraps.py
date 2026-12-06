"""Index entries a layout engine printed over more than one line.

An entry continues on the next line when its line ends in a hyphen before a lowercase letter --
a word broken across lines -- or when a parenthesis it opens closes on a later line. A line that
prints no pages also continues onto a line that opens with a parenthesis (``(CGRO)``) or a dot
leader (``....218, 221-223``): the layout engine moved the entry's acronym or pages down. The lines
of one entry are read as one line: their breaks turn to spaces, keeping every offset. A label
leaves out the hyphen of a broken word, the rule the projection uses to join a block's lines,
and keeps a hyphen before a capital (``(P-`` / ``POD)``). A parenthesis that does not close
within ``MAX_WRAP_LINES`` lines, or that a line printing pages leaves open, is not a wrap: the
layout engine lost the rest of the line (``Magnetoplasma (VAS-``), and no line joined while it
was open belongs to the entry, not even a lowercase one after its hyphen.
"""

import re
from itertools import pairwise

from book_ocr.knowledge.core.ontology.claims import Span
from book_ocr.recovery.publication.citations.index_segments import index_segments
from book_ocr.recovery.publication.citations.index_tails import index_line_parts

# The most printed lines one index entry is read across.
MAX_WRAP_LINES = 3
_HEADING = re.compile(r"^\s{0,3}#{1,6}(\s|$)")
# What opens a line that finishes an entry the line before printed without pages.
_TAIL_OPENING = re.compile(r"^\s*(?:\(|\.{2,})")
# ``[start, end)`` a label leaves out where a line wraps inside a word.
Cut = tuple[int, int]
Line = tuple[int, str]


def joined(text: str) -> tuple[str, tuple[Cut, ...]]:
    """``text`` with each wrapped entry on one line, and the cuts its labels leave out."""
    lines = index_segments(text)
    chars = list(text)
    cuts: list[Cut] = []
    index = 0
    while index < len(lines):
        group = _entry(lines, index)
        for (offset, body), (following, after) in pairwise(group):
            for position in range(offset + len(body), following):
                chars[position] = " "
            cut = _cut(offset, body, following, after)
            if cut is not None:
                cuts.append(cut)
        index += len(group)
    return "".join(chars), tuple(cuts)


def spliced(span: Span, cuts: tuple[Cut, ...]) -> Span:
    """``span`` reading its wrapped words whole."""
    inside = tuple(cut for cut in cuts if span.start <= cut[0] and cut[1] <= span.end)
    return Span(span.doc, span.start, span.end, inside) if inside else span


def _entry(lines: tuple[Line, ...], index: int) -> list[Line]:
    """The lines of the entry that opens at ``index``: one, unless it wraps."""
    group = [lines[index]]
    # Whether a parenthesis was open at each join after the first line.
    inside: list[bool] = []
    if _HEADING.match(group[0][1]):
        return group
    while len(group) < MAX_WRAP_LINES and index + len(group) < len(lines):
        body, following = group[-1][1], lines[index + len(group)][1]
        if not following.strip() or _HEADING.match(following):
            break
        open_paren = _depth(group) > 0
        if not _broken_word(body, following) and not (
            (open_paren or _TAIL_OPENING.match(following)) and not _prints_pages(body)
        ):
            break
        inside.append(open_paren)
        group.append(lines[index + len(group)])
    while inside and inside[-1] and _depth(group) > 0:
        # The parenthesis never closes: the lines joined inside it are entries of their own.
        inside.pop()
        group.pop()
    return group


def _broken_word(body: str, following: str) -> bool:
    stripped = body.rstrip()
    return stripped.endswith("-") and stripped[-2:-1].isalpha() and following.lstrip()[:1].islower()


def _depth(group: list[Line]) -> int:
    text = "".join(body for _offset, body in group)
    return text.count("(") - text.count(")")


def _prints_pages(body: str) -> bool:
    return any(part.pages for part in index_line_parts(body))


def _cut(offset: int, body: str, following: int, after: str) -> Cut | None:
    stripped = body.rstrip()
    if not stripped.endswith("-"):
        return None
    hyphen = offset + len(stripped) - 1
    first = following + len(after) - len(after.lstrip())
    return (hyphen, first) if after.lstrip()[:1].islower() else (hyphen + 1, first)
