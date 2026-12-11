"""Group the pages of several scans that show the same page of the edition.

Text decides identity and the folio decides order, because a folio is the reading most often
wrong on a damaged scan. In order: a page the scan holds twice joins its first copy; pages of
different scans whose word bigrams match strongly join; groups whose printed numbers agree join
unless their text contradicts it, which is a recorded conflict; and a page with too little text to
match joins another scan's page at the same place after the same printed page. A group never
holds two pages of one scan except a scan's copies of one page.
"""

from collections import Counter
from dataclasses import dataclass
from itertools import pairwise

from book_ocr.contracts.multiscan import SlotConflict
from book_ocr.recovery.multiscan.constants import (
    CONFLICT_SIMILARITY,
    MATCH_INDEX_MAX_PAGES,
    MATCH_SHORTLIST,
    MATCH_SIMILARITY,
    MIN_MATCH_WORDS,
    OBSERVED_FOLIO_WEIGHT,
)
from book_ocr.recovery.multiscan.profile import PageProfile

Bigram = tuple[str, str]
# The numbered page before an unnumbered one, as (series rank, value), and how many pages on.
Anchor = tuple[tuple[int, int], int]


@dataclass(frozen=True, slots=True)
class Candidate:
    """One scan's page, offered for one slot."""

    scan: int
    page: PageProfile
    bigrams: frozenset[Bigram]
    anchor: Anchor

    @property
    def matchable(self) -> bool:
        return self.page.words >= MIN_MATCH_WORDS


def bigrams(tokens: tuple[str, ...]) -> frozenset[Bigram]:
    if len(tokens) == 1:
        return frozenset({(tokens[0], "")})
    return frozenset(pairwise(tokens))


def similarity(left: frozenset[Bigram], right: frozenset[Bigram]) -> float:
    """Jaccard similarity of two pages' word bigrams."""
    union = len(left | right)
    return 0.0 if union == 0 else len(left & right) / union


class Groups:
    """Union-find over candidates that keeps each group's scans."""

    def __init__(self, nodes: list[Candidate]) -> None:
        self.nodes = nodes
        self._parent = list(range(len(nodes)))
        self._scans = [{node.scan} for node in nodes]

    def find(self, item: int) -> int:
        while self._parent[item] != item:
            self._parent[item] = self._parent[self._parent[item]]
            item = self._parent[item]
        return item

    def scans(self, item: int) -> set[int]:
        return self._scans[self.find(item)]

    def apart(self, left: int, right: int) -> bool:
        """True when the two groups differ and share no scan, so they may join."""
        a, b = self.find(left), self.find(right)
        return a != b and not (self._scans[a] & self._scans[b])

    def union(self, left: int, right: int) -> None:
        a, b = sorted((self.find(left), self.find(right)))
        if a != b:
            self._parent[b] = a
            self._scans[a] |= self._scans[b]

    def roots(self) -> dict[int, list[int]]:
        members: dict[int, list[int]] = {}
        for item in range(len(self.nodes)):
            members.setdefault(self.find(item), []).append(item)
        return members


def join_copies(groups: Groups) -> None:
    first: dict[tuple[int, int], int] = {}
    for index, node in enumerate(groups.nodes):
        first[(node.scan, node.page.pdf_page)] = index
    for index, node in enumerate(groups.nodes):
        original = first.get((node.scan, node.page.copy_of or 0))
        if original is not None:
            groups.union(original, index)


def join_by_text(groups: Groups) -> None:
    """Join each page to the most similar page of another scan, when similar enough."""
    index = _text_index(groups.nodes)
    for item, node in enumerate(groups.nodes):
        if node.matchable and node.page.copy_of is None:
            best = _best_text_match(groups, item, index)
            if best is not None:
                groups.union(item, best)


def _text_index(nodes: list[Candidate]) -> dict[Bigram, list[int]]:
    """Pages by the bigrams they hold, without bigrams too common to tell pages apart."""
    index: dict[Bigram, list[int]] = {}
    for item, node in enumerate(nodes):
        if node.matchable and node.page.copy_of is None:
            for gram in node.bigrams:
                index.setdefault(gram, []).append(item)
    return {gram: items for gram, items in index.items() if len(items) <= MATCH_INDEX_MAX_PAGES}


def _best_text_match(groups: Groups, item: int, index: dict[Bigram, list[int]]) -> int | None:
    nodes = groups.nodes
    node = nodes[item]
    shared: Counter[int] = Counter()
    for gram in node.bigrams:
        shared.update(other for other in index.get(gram, ()) if nodes[other].scan != node.scan)
    shortlist = [other for other, _ in shared.most_common(MATCH_SHORTLIST)]
    scored = [
        (similarity(node.bigrams, nodes[other].bigrams), other)
        for other in shortlist
        if groups.apart(item, other)
    ]
    best = max(scored, default=None, key=lambda pair: pair[0])
    return best[1] if best is not None and best[0] >= MATCH_SIMILARITY else None


def group_key(nodes: list[Candidate], members: list[int]) -> PageProfile | None:
    """The page whose printed number the group takes: a read folio outweighs a fitted one."""
    votes: dict[str, int] = {}
    holder: dict[str, PageProfile] = {}
    for item in sorted(members, key=lambda m: (nodes[m].scan, nodes[m].page.pdf_page)):
        page = nodes[item].page
        if page.key is None or page.copy_of is not None:
            continue
        votes[page.key] = votes.get(page.key, 0) + (OBSERVED_FOLIO_WEIGHT if page.observed else 1)
        holder.setdefault(page.key, page)
    if not votes:
        return None
    best = max(votes.values())
    return next(holder[key] for key in holder if votes[key] == best)


def join_by_key(groups: Groups) -> list[SlotConflict]:
    """Join groups that share a printed number unless their text says otherwise."""
    nodes = groups.nodes
    by_key: dict[str, list[list[int]]] = {}
    for members in groups.roots().values():
        page = group_key(nodes, members)
        if page is not None and page.key is not None:
            by_key.setdefault(page.key, []).append(members)
    conflicts: list[SlotConflict] = []
    for clusters in by_key.values():
        kept: list[list[int]] = [clusters[0]]
        for cluster in clusters[1:]:
            target, clash = _compatible(groups, kept, cluster)
            if target is not None:
                groups.union(target[0], cluster[0])
                target.extend(cluster)
            else:
                kept.append(cluster)
                if clash is not None:
                    conflicts.append(clash)
    return conflicts


def _compatible(
    groups: Groups, kept: list[list[int]], cluster: list[int]
) -> tuple[list[int] | None, SlotConflict | None]:
    clash: SlotConflict | None = None
    for other in kept:
        if not groups.apart(other[0], cluster[0]):
            continue
        best = _best_pair(groups.nodes, other, cluster)
        if best is None or best[0] >= CONFLICT_SIMILARITY:
            return other, None
        clash = clash or _conflict(groups.nodes, best)
    return None, clash


def _best_pair(
    nodes: list[Candidate], left: list[int], right: list[int]
) -> tuple[float, int, int] | None:
    best: tuple[float, int, int] | None = None
    for a in left:
        for b in right:
            if nodes[a].matchable and nodes[b].matchable:
                score = similarity(nodes[a].bigrams, nodes[b].bigrams)
                if best is None or score > best[0]:
                    best = (score, a, b)
    return best


def _conflict(nodes: list[Candidate], pair: tuple[float, int, int]) -> SlotConflict:
    score, kept, other = pair
    return SlotConflict(
        printed=nodes[other].page.printed or "",
        scan=nodes[other].scan,
        pdf_page=nodes[other].page.pdf_page,
        other_scan=nodes[kept].scan,
        other_pdf_page=nodes[kept].page.pdf_page,
        similarity=round(score, 4),
    )


def join_by_anchor(groups: Groups) -> None:
    """A page too short to match, with no number, joins another scan's at the same place."""
    nodes = groups.nodes
    seen: dict[Anchor, list[int]] = {}
    for members in groups.roots().values():
        if len(members) != 1:
            continue
        node = nodes[members[0]]
        if node.matchable or group_key(nodes, members) is not None:
            continue
        target = next(
            (other for other in seen.get(node.anchor, ()) if groups.apart(other, members[0])),
            None,
        )
        if target is not None:
            groups.union(target, members[0])
        else:
            seen.setdefault(node.anchor, []).append(members[0])
