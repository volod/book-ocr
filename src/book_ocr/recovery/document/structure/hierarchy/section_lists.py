"""The list of its own sections a chapter opening prints, which is contents, not headings.

Three or more numbered lines of one level whose last numbers count up by one, stacked close on
the page with at most one other line between two of them (the subsections a list names under a
section), are that chapter's own contents. Each section's heading is where its text starts,
later in the book; read here, every one would be a duplicate.
"""

from itertools import pairwise

# At least this many consecutive section numbers make a list rather than a heading.
SECTION_LIST_RUN = 3
# A list entry may be followed by one line (its subsections) before the next entry.
SECTION_LIST_GAP = 1
# Entries of a list sit this close: at most this fraction of the page height apart.
SECTION_LIST_STEP = 0.045

# position among the page's body lines, level, number, top as a fraction of the page height
Numbered = tuple[int, str, str, float]


def section_list_positions(found: list[Numbered]) -> set[int]:
    """Positions of every line that belongs to a stacked, counting run of section numbers."""
    listed: set[int] = set()
    run: list[Numbered] = []
    for item in found:
        if run and _follows(run[-1], item):
            run.append(item)
            continue
        _keep(run, listed)
        run = [item]
    _keep(run, listed)
    return listed


def _keep(run: list[Numbered], listed: set[int]) -> None:
    if len(run) >= SECTION_LIST_RUN and all(_follows(a, b) for a, b in pairwise(run)):
        listed.update(item[0] for item in run)


def _follows(previous: Numbered, current: Numbered) -> bool:
    before, level, number, top = previous
    after, next_level, next_number, next_top = current
    if not 0 < after - before <= SECTION_LIST_GAP + 1 or next_level != level:
        return False
    if not 0 <= next_top - top <= SECTION_LIST_STEP:
        return False
    head, _, tail = next_number.rpartition(".")
    last_head, _, last_tail = number.rpartition(".")
    if head != last_head or not (tail.isdigit() and last_tail.isdigit()):
        return False
    return int(tail) == int(last_tail) + 1
