"""How two recovered results relate: the same scan, edition, or text, a part, or unrelated.

The decision reads the bibliographic fields and the full anchor sets of both results, in the
fixed order the specification gives, and keeps the numbers it decided on so a person can check
them.
"""

from dataclasses import dataclass
from typing import Literal

from book_ocr.contracts.identity import DocumentIdentity
from book_ocr.recovery.identity.constants import (
    DISJOINT_CONTAINMENT,
    MIN_ANCHORS,
    PART_CONTAINMENT,
    SAME_TEXT_JACCARD,
    SHARED_TOKENS_SAME_TEXT,
    UNRELATED_JACCARD,
)

RelationKind = Literal[
    "same-scan",
    "same-edition",
    "conflict",
    "same-text",
    "part-of",
    "contains",
    "other-edition",
    "unrelated",
    "uncertain",
]


@dataclass(frozen=True, slots=True)
class Overlap:
    """Anchor overlap of two results; None where either side has too few anchors."""

    jaccard: float | None
    left_in_right: float | None
    right_in_left: float | None
    shared_tokens: int


@dataclass(frozen=True, slots=True)
class Relation:
    """The relation of a left result to a right result, and why."""

    kind: RelationKind
    reason: str
    overlap: Overlap
    shared_isbns: tuple[str, ...]


def overlap(
    left: DocumentIdentity,
    right: DocumentIdentity,
    left_anchors: frozenset[int],
    right_anchors: frozenset[int],
) -> Overlap:
    """Jaccard and both containments of the anchor sets, and the shared text-key tokens."""
    tokens = {token.token for token in left.text_key.tokens} & {
        token.token for token in right.text_key.tokens
    }
    if min(len(left_anchors), len(right_anchors)) < MIN_ANCHORS:
        return Overlap(None, None, None, len(tokens))
    shared = len(left_anchors & right_anchors)
    union = len(left_anchors | right_anchors)
    return Overlap(
        round(shared / union, 4),
        round(shared / len(left_anchors), 4),
        round(shared / len(right_anchors), 4),
        len(tokens),
    )


def relate(
    left: DocumentIdentity,
    right: DocumentIdentity,
    left_anchors: frozenset[int],
    right_anchors: frozenset[int],
) -> Relation:
    """The relation of ``left`` to ``right``."""
    measured = overlap(left, right, left_anchors, right_anchors)
    isbns = tuple(sorted(_isbns(left) & _isbns(right)))
    kind, reason = _decide(left, right, measured, isbns)
    return Relation(kind, reason, measured, isbns)


def _decide(
    left: DocumentIdentity, right: DocumentIdentity, measured: Overlap, isbns: tuple[str, ...]
) -> tuple[RelationKind, str]:
    if left.source_sha256 == right.source_sha256:
        return "same-scan", "the source digests are equal"
    disjoint = (
        measured.left_in_right is not None
        and measured.right_in_left is not None
        and max(measured.left_in_right, measured.right_in_left) < DISJOINT_CONTAINMENT
    )
    if isbns:
        if disjoint:
            return "conflict", f"ISBN {isbns[0]} is shared but the text is disjoint"
        return "same-edition", f"ISBN {isbns[0]} is shared"
    return _by_content(left, right, measured, disjoint)


def _by_content(
    left: DocumentIdentity, right: DocumentIdentity, measured: Overlap, disjoint: bool
) -> tuple[RelationKind, str]:
    differences = _differences(left, right)
    agree = not differences and _agree(left, right)
    part = _part(measured)
    if part is not None:
        return part
    work = _same_work(left, right)
    # A printed year or edition that differs names another edition, however much text it shares.
    if work and {"year", "edition"} & set(differences):
        return "other-edition", f"the title and creator agree; {', '.join(differences)} differ"
    if measured.jaccard is not None and measured.jaccard >= SAME_TEXT_JACCARD:
        return _same_text(measured.jaccard, agree, differences)
    if work and differences:
        return "other-edition", f"the title and creator agree; {', '.join(differences)} differ"
    if agree and not disjoint:
        return "same-edition", "the title, creator, year, and edition agree"
    if measured.shared_tokens >= SHARED_TOKENS_SAME_TEXT:
        return "same-text", f"{measured.shared_tokens} text-key tokens are shared"
    apart = measured.jaccard is not None and measured.jaccard < UNRELATED_JACCARD
    if apart and not work:
        return "unrelated", f"anchor Jaccard {measured.jaccard}, no shared field"
    return "uncertain", "the evidence settles no relation; compare the numbers"


def _same_text(jaccard: float, agree: bool, differences: list[str]) -> tuple[RelationKind, str]:
    if agree:
        return "same-edition", "the text and the citation agree"
    named = f"; they differ in {', '.join(differences)}" if differences else ""
    return "same-text", f"anchor Jaccard {jaccard}{named}"


def _part(measured: Overlap) -> tuple[RelationKind, str] | None:
    """Most of one result lies in the other, and most of the other does not lie in it."""
    left_in, right_in = measured.left_in_right, measured.right_in_left
    if left_in is None or right_in is None:
        return None
    if left_in >= PART_CONTAINMENT > right_in:
        return "part-of", f"{left_in:.0%} of its anchors lie in the other result"
    if right_in >= PART_CONTAINMENT > left_in:
        return "contains", f"{right_in:.0%} of the other result's anchors lie in it"
    return None


def _isbns(identity: DocumentIdentity) -> set[str]:
    return {isbn.normalized for isbn in identity.bibliographic.isbns}


def _same_work(left: DocumentIdentity, right: DocumentIdentity) -> bool:
    a, b = left.bibliographic, right.bibliographic
    if a.title is None or b.title is None or a.title.normalized != b.title.normalized:
        return False
    if a.creators and b.creators:
        return a.creators[0].family.casefold() == b.creators[0].family.casefold()
    return True


def _agree(left: DocumentIdentity, right: DocumentIdentity) -> bool:
    """Title, first creator, and year on both and equal; the edition equal or absent on both."""
    a, b = left.bibliographic, right.bibliographic
    if not (_same_work(left, right) and a.creators and b.creators):
        return False
    if a.year is None or b.year is None or a.year.normalized != b.year.normalized:
        return False
    editions = (a.edition, b.edition)
    if editions[0] is None or editions[1] is None:
        return editions[0] is editions[1]
    return editions[0].normalized == editions[1].normalized


def _differences(left: DocumentIdentity, right: DocumentIdentity) -> list[str]:
    a, b = left.bibliographic, right.bibliographic
    found: list[str] = []
    if a.isbns and b.isbns:
        found.append("ISBN")
    for name, x, y in (("year", a.year, b.year), ("edition", a.edition, b.edition)):
        if x is not None and y is not None and x.normalized != y.normalized:
            found.append(name)
    return found
