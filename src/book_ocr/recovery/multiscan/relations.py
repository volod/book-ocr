"""How the input scans of a multi-scan recovery relate, by their identity records.

Every pair of inputs gets the relation `book-ocr identify-match` would print. A pair that reads
`other-edition` or `conflict` is not one edition: the merge refuses it unless the operator states
why it is merged anyway. A pair the records cannot settle (`uncertain`), or that shares no work
and no text (`unrelated`), is named in the recommendation for the operator to check; a supplement
scan of missing pages shares no text and reads `unrelated`, so the merge does not refuse it.
"""

from collections.abc import Sequence
from itertools import combinations

from book_ocr.contracts.multiscan import ScanRelation, ScanSummary
from book_ocr.recovery.identity.match import Identity
from book_ocr.recovery.identity.relation import relate

# Relations the records leave open; the recommendation asks the operator to check them.
_UNSETTLED = frozenset({"uncertain", "unrelated"})


def relate_scans(identities: Sequence[Identity]) -> list[ScanRelation]:
    """Every pair of inputs, in input order, with its relation and the numbers behind it."""
    rows = []
    for (left_index, left), (right_index, right) in combinations(enumerate(identities), 2):
        found = relate(left.record, right.record, left.anchors, right.anchors)
        rows.append(
            ScanRelation(
                scan=left_index,
                other_scan=right_index,
                relation=found.kind,
                reason=found.reason,
                shared_tokens=found.overlap.shared_tokens,
                jaccard=found.overlap.jaccard,
                shared_isbns=list(found.shared_isbns),
            )
        )
    return rows


def refused(relations: Sequence[ScanRelation]) -> list[ScanRelation]:
    """The pairs that are not one edition."""
    return [row for row in relations if row.refused]


def identity_text(summaries: Sequence[ScanSummary], relations: Sequence[ScanRelation]) -> str:
    """Sentences for the recommendation: refused pairs first, then pairs left to check."""
    text = ""
    for row in relations:
        left, right = summaries[row.scan].label, summaries[row.other_scan].label
        if row.refused:
            text += (
                f" {left} and {right} are not one edition ({row.relation}: {row.reason}); "
                "a merge refuses them unless you state why they are merged anyway."
            )
        elif row.relation in _UNSETTLED:
            text += (
                f" Check that {left} and {right} hold one edition: "
                f"their identity records read {row.relation}."
            )
    return text
