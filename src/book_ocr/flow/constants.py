"""Thresholds for the flow builder's line runs and passage joins."""

from typing import Final

# A line whose left edge jumps by more than this fraction of the page width is
# the other column, so it does not continue the paragraph.
COLUMN_BREAK: Final = 0.15
# After a sentence, an indent of more than this fraction of the line box starts
# a paragraph. Scan skew is smaller than that.
INDENT_FRACTION: Final = 0.45
# A line whose top has dropped by more than this multiple of the line-box
# height is a new paragraph. Body lines overlap, so the gap between boxes is
# the wrong signal: a footnote sits one line-height below the last body line.
LINE_STEP_BREAK: Final = 1.25
# A one-line box holds about width / (this fraction of its height) characters, so
# chars * fraction * height / width is near 1 for a line and grows as lines squared.
CHAR_WIDTH_FRACTION: Final = 0.5
# A page whose median body block scores above this is read as paragraph regions, not lines.
# On the target scan's runs, 0 of 1,067 line-engine pages and 1,013 of 1,040 layout-engine
# pages pass it.
REGION_PAGE_RATIO: Final = 3.0
# A block that scores above this holds three or more lines: a paragraph region, not a line,
# so one that ends a sentence is finished even on a page of mostly short blocks.
TALL_REGION_RATIO: Final = 8.0
# A join's two seam lines must read as prose: this many words, and this share of letters
# and spaces. Margin specks, diagram labels, and contents leaders fail it.
PROSE_WORDS: Final = 3
PROSE_LETTERS: Final = 0.6
# A body block whose box comes this close to the page's side edge is a speck, not a passage.
EDGE_FRACTION: Final = 0.01
# A word broken at a column's foot continues at the next column's head, at least this many of
# the head's line heights higher up the page.
BROKEN_WORD_RISE: Final = 10
# A column's head lines up with the lines below it in that column: its left edge lies within
# this fraction of the page width of one of theirs, paragraph indent included.
COLUMN_ALIGN: Final = 0.05
# A citation moves an asset only from the asset's own page or the page before it.
CITATION_PAGE_REACH: Final = 1

# Flags on an item the builder kept apart because it could not settle the join or the move.
JOIN_UNCLEAR: Final = "join-unclear"
PLACEMENT_UNCLEAR: Final = "placement-unclear"

# Roles that are page furniture rather than content. They never stop a join.
FURNITURE_ROLES: Final = frozenset(
    {"running-header", "page-number", "ornament", "neighbour-page-bleed"}
)
# Roles that stand for content the page did not yield. A join never crosses them.
MARKER_ROLES: Final = frozenset({"page-failed", "missing-block", "blank", "omission"})
