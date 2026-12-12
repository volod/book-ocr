"""Match pages by their word bigrams, with lower scores allowed along a confirmed run."""

from collections import Counter
from collections.abc import Iterable

from book_ocr.recovery.multiscan.constants import (
    MATCH_INDEX_MAX_PAGES,
    MATCH_SHORTLIST,
    MATCH_SIMILARITY,
)
from book_ocr.recovery.multiscan.groups import Bigram, Candidate, Groups, similarity

# Neighbours need substantial overlap at the same offset from a confirmed match.
NEIGHBOUR_SIMILARITY = 0.30
NEIGHBOUR_SHARED_BIGRAMS = 64


def join_by_text(groups: Groups) -> None:
    """Join standalone matches before tracing adjacent matches with noisier readings."""
    nodes = groups.nodes
    by_page = {
        (node.scan, node.page.pdf_page): item
        for item, node in enumerate(nodes)
        if node.matchable and node.page.copy_of is None
    }
    index = _text_index(nodes, by_page.values())
    matches = {match for item in by_page.values() for match in _text_matches(nodes, item, index)}
    anchors: list[tuple[int, int]] = []
    for _, left, right in sorted(matches, key=lambda match: (-match[0], match[1], match[2])):
        if groups.apart(left, right):
            groups.union(left, right)
            anchors.append((left, right))
    for left, right in anchors:
        _follow(groups, (left, right), by_page, -1)
        _follow(groups, (left, right), by_page, 1)


def _follow(
    groups: Groups, pair: tuple[int, int], by_page: dict[tuple[int, int], int], step: int
) -> None:
    left, right = (groups.nodes[item] for item in pair)
    while True:
        a = by_page.get((left.scan, left.page.pdf_page + step))
        b = by_page.get((right.scan, right.page.pdf_page + step))
        if a is None or b is None or not groups.apart(a, b):
            return
        left, right = groups.nodes[a], groups.nodes[b]
        if not _neighbours_agree(left, right):
            return
        groups.union(a, b)


def _neighbours_agree(left: Candidate, right: Candidate) -> bool:
    if (
        left.page.observed
        and right.page.observed
        and left.page.number is not None
        and right.page.number is not None
        and left.page.number != right.page.number
    ):
        return False
    return (
        len(left.bigrams & right.bigrams) >= NEIGHBOUR_SHARED_BIGRAMS
        and similarity(left.bigrams, right.bigrams) >= NEIGHBOUR_SIMILARITY
    )


def _text_index(nodes: list[Candidate], items: Iterable[int]) -> dict[Bigram, list[int]]:
    """Pages by the bigrams they hold, without bigrams too common to tell pages apart."""
    index: dict[Bigram, list[int]] = {}
    for item in items:
        for gram in nodes[item].bigrams:
            index.setdefault(gram, []).append(item)
    return {gram: items for gram, items in index.items() if len(items) <= MATCH_INDEX_MAX_PAGES}


def _text_matches(
    nodes: list[Candidate], item: int, index: dict[Bigram, list[int]]
) -> list[tuple[float, int, int]]:
    node = nodes[item]
    shared: Counter[int] = Counter()
    for gram in node.bigrams:
        shared.update(other for other in index.get(gram, ()) if nodes[other].scan != node.scan)
    shortlist = sorted(shared, key=lambda other: (-shared[other], other))[:MATCH_SHORTLIST]
    return [
        (score, min(item, other), max(item, other))
        for other in shortlist
        if (score := similarity(node.bigrams, nodes[other].bigrams)) >= MATCH_SIMILARITY
    ]
