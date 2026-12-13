"""Align the pages of several scans of one edition into ordered slots.

A slot is one page of the edition: the group of pages the scans hold for it (see `groups`). A
slot takes the printed number its pages vote for and sorts by it. An unnumbered slot sorts after
its nearest preceding numbered slot in the scans that hold it. Two slots that share a number but
not their text both stay, and the conflict is recorded.
"""

from dataclasses import dataclass, field

from book_ocr.contracts.multiscan import SlotConflict
from book_ocr.recovery.multiscan.groups import (
    Anchor,
    Candidate,
    Groups,
    bigrams,
    group_key,
    join_by_anchor,
    join_by_key,
    join_copies,
)
from book_ocr.recovery.multiscan.profile import PageProfile, ScanProfile
from book_ocr.recovery.multiscan.text_match import join_by_text

# Room in a slot's tie-break for every PDF page of one scan.
_SCAN_STRIDE = 1_000_000


@dataclass
class Slot:
    """One page of the edition and every scan's candidates for it."""

    slot_id: str
    printed: str | None
    scheme: str
    sort_key: tuple[int, int, int, int, int]
    candidates: list[Candidate] = field(default_factory=list)

    def scans(self) -> set[int]:
        return {candidate.scan for candidate in self.candidates}

    def has_content(self, scan: int | None = None) -> bool:
        """True when a candidate (of `scan`, when given) recovered and has content words."""
        return any(
            not candidate.page.failed and candidate.page.words > 0
            for candidate in self.candidates
            if scan is None or candidate.scan == scan
        )


@dataclass(frozen=True, slots=True)
class Alignment:
    """The slots in edition order, and the printed numbers whose pages disagreed."""

    slots: tuple[Slot, ...]
    conflicts: tuple[SlotConflict, ...]


def align(scans: list[ScanProfile]) -> Alignment:
    """Every page of every scan, placed in exactly one slot."""
    groups = Groups(_candidates(scans))
    join_copies(groups)
    join_by_text(groups)
    conflicts = join_by_key(groups)
    join_by_anchor(groups)
    roots = groups.roots()
    keys = {root: group_key(groups.nodes, members) for root, members in roots.items()}
    anchors = _aligned_anchors(groups, keys)
    slots = [_slot(groups.nodes, members, keys[root], anchors) for root, members in roots.items()]
    slots.sort(key=lambda slot: slot.sort_key)
    return Alignment(_distinct_ids(slots), tuple(conflicts))


def _candidates(scans: list[ScanProfile]) -> list[Candidate]:
    nodes: list[Candidate] = []
    for index, scan in enumerate(scans):
        previous: tuple[int, int] = (0, 0)
        offset = 0
        for page in scan.pages:
            if page.copy_of is None and page.number is not None:
                previous, offset = page.number, 0
            else:
                offset += 1
            anchor: Anchor = (previous, offset)
            nodes.append(Candidate(index, page, bigrams(page.tokens), anchor))
    return nodes


def _aligned_anchors(groups: Groups, keys: dict[int, PageProfile | None]) -> list[Anchor]:
    """Use the preceding slot's agreed folio even when this scan missed it."""
    anchors: list[Anchor] = []
    by_scan: dict[int, Anchor] = {}
    for item, node in enumerate(groups.nodes):
        previous, offset = by_scan.get(node.scan, ((0, 0), 0))
        keyed = keys[groups.find(item)]
        if node.page.copy_of is None and keyed is not None and keyed.number is not None:
            anchor = (keyed.number, 0)
        else:
            anchor = (previous, offset + 1)
        anchors.append(anchor)
        by_scan[node.scan] = anchor
    return anchors


def _slot(
    nodes: list[Candidate], members: list[int], keyed: PageProfile | None, anchors: list[Anchor]
) -> Slot:
    ordered = sorted(members, key=lambda item: (nodes[item].scan, nodes[item].page.pdf_page))
    first = nodes[ordered[0]]
    tiebreak = first.scan * _SCAN_STRIDE + first.page.pdf_page
    candidates = [nodes[item] for item in ordered]
    if keyed is not None and keyed.number is not None:
        rank, value = keyed.number
        sort_key = (rank, value, 0, 0, tiebreak)
        return Slot(f"{keyed.key}", keyed.printed, keyed.scheme, sort_key, candidates)
    (rank, value), offset = min(
        (anchors[item] for item in ordered if nodes[item].page.copy_of is None),
        key=_anchor_preference,
        default=anchors[ordered[0]],
    )
    slot_id = f"unnumbered:{first.scan}:{first.page.pdf_page}"
    return Slot(slot_id, None, "none", (rank, value, 1, offset, tiebreak), candidates)


def _anchor_preference(anchor: Anchor) -> tuple[bool, int]:
    """Prefer a numbered predecessor, then the one nearest in the PDF."""
    (rank, _), offset = anchor
    return rank == 0, offset if rank else 0


def _distinct_ids(slots: list[Slot]) -> tuple[Slot, ...]:
    """A second slot with one printed number gets `#2`, a third `#3`."""
    seen: dict[str, int] = {}
    for slot in slots:
        seen[slot.slot_id] = seen.get(slot.slot_id, 0) + 1
        if seen[slot.slot_id] > 1:
            slot.slot_id = f"{slot.slot_id}#{seen[slot.slot_id]}"
    return tuple(slots)
