"""The one-line choice a comparison ends with, and what each scan contributes to a merge."""

from collections import Counter
from collections.abc import Sequence

from book_ocr.contracts.multiscan import Contribution, Recommendation, ScanRelation, ScanSummary
from book_ocr.recovery.multiscan.align import Alignment, Slot
from book_ocr.recovery.multiscan.constants import SHARED_SHARE
from book_ocr.recovery.multiscan.ranges import printed_ranges
from book_ocr.recovery.multiscan.rank import Ranked
from book_ocr.recovery.multiscan.relations import identity_text


def recommend(
    summaries: list[ScanSummary],
    alignment: Alignment,
    ranked: tuple[Ranked, ...],
    use_share: float,
    relations: Sequence[ScanRelation] = (),
) -> Recommendation:
    """Use the best complete scan when one leads almost every slot it holds; else merge.

    The summary ends with a caution for each scan that may be another edition, by its shared
    pages and by its identity record's relation to the others.
    """
    pairs = list(zip(alignment.slots, ranked, strict=True))
    eligible: list[tuple[float, float, int]] = []
    for summary in summaries:
        index = summary.scan
        lacking = [slot for slot in alignment.slots if index not in slot.scans()]
        if any(slot.has_content() for slot in lacking) or summary.slots_held == 0:
            continue
        led = sum(index in ranking.leaders for slot, ranking in pairs if index in slot.scans())
        share = led / summary.slots_held
        if share >= use_share:
            eligible.append((share, -summary.uncertain_per_1000_words, -index))
    contributions = _contributions(summaries, pairs)
    if eligible:
        chosen = summaries[-max(eligible)[2]]
        return Recommendation(
            action="use",
            scan=chosen.scan,
            summary=_use_text(chosen, summaries, pairs) + _cautions(summaries, relations),
            contributions=contributions,
        )
    base = max(contributions, key=lambda item: (item.slots, -item.scan))
    return Recommendation(
        action="merge",
        scan=base.scan,
        summary=_merge_text(base, summaries, contributions, len(pairs))
        + _cautions(summaries, relations),
        contributions=contributions,
    )


def _cautions(summaries: list[ScanSummary], relations: Sequence[ScanRelation]) -> str:
    return _edition_text(summaries) + identity_text(summaries, relations)


def _edition_text(summaries: list[ScanSummary]) -> str:
    """A caution for each scan that shares less than half its pages with the others."""
    loose = [
        summary
        for summary in summaries
        if summary.slots_held and summary.shared_slots / summary.slots_held < SHARED_SHARE
    ]
    return "".join(
        f" Check that {summary.label} is the same edition: it shares {summary.shared_slots} "
        f"of its {summary.slots_held} pages with the other scans."
        for summary in loose
    )


def _contributions(
    summaries: list[ScanSummary], pairs: list[tuple[Slot, Ranked]]
) -> list[Contribution]:
    winners: dict[int, list[Slot]] = {summary.scan: [] for summary in summaries}
    for slot, ranking in pairs:
        winners[slot.candidates[ranking.winner].scan].append(slot)
    return [
        Contribution(
            scan=scan,
            slots=len(slots),
            printed=printed_ranges([slot for slot in slots if slot.printed is not None]),
            unnumbered=sum(slot.printed is None for slot in slots),
        )
        for scan, slots in winners.items()
    ]


def _use_text(
    chosen: ScanSummary, summaries: list[ScanSummary], pairs: list[tuple[Slot, Ranked]]
) -> str:
    led = sum(
        chosen.scan in ranking.leaders for slot, ranking in pairs if chosen.scan in slot.scans()
    )
    share = 100 * led / chosen.slots_held
    text = (
        f"Use {chosen.label}: it holds every page with content that another scan holds and "
        f"leads {led} of its {chosen.slots_held} pages ({share:.1f}%)."
    )
    better = Counter(
        slot.candidates[ranking.winner].scan
        for slot, ranking in pairs
        if ranking.decided and chosen.scan not in ranking.leaders
    )
    if better:
        others = ", ".join(f"{summaries[scan].label} on {count}" for scan, count in better.items())
        text += f" Other scans read a few pages better ({others}); a merge would change only those."
    return text


def _merge_text(
    base: Contribution,
    summaries: list[ScanSummary],
    contributions: list[Contribution],
    total: int,
) -> str:
    parts = [
        f"Merge: no single scan is both complete and best. {summaries[base.scan].label} "
        f"supplies {base.slots} of {total} pages"
    ]
    for item in contributions:
        if item.scan == base.scan or item.slots == 0:
            continue
        detail = [f"printed {', '.join(item.printed)}"] if item.printed else []
        if item.unnumbered:
            detail.append(f"{item.unnumbered} unnumbered")
        parts.append(f"{summaries[item.scan].label} supplies {item.slots} ({'; '.join(detail)})")
    lacks = [
        f"{summary.label} lacks printed {', '.join(summary.lacks)}"
        for summary in summaries
        if summary.lacks
    ]
    text = "; ".join(parts) + "."
    if lacks:
        text += " " + "; ".join(lacks) + "."
    return text
