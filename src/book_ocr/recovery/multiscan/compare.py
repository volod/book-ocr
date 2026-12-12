"""Compare two or more recovered scans of one edition and recommend one of them or a merge.

The recommendation is "use" a scan when no other scan holds a page with content that it lacks
and its best copy leads (wins or ties) almost every slot it holds. Otherwise it is "merge", with
what each scan would supply. Each scan is named by its citation, and every pair of scans is
related by their identity records; a result whose identity is missing or stale is identified
again with the local rules, as publication does. The counts behind it are in the record.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

from book_ocr.contracts.identity import DocumentIdentity
from book_ocr.contracts.multiscan import (
    COMPARISON_SCHEMA_ID,
    MULTISCAN_SCHEMA_VERSION,
    ComparisonSlot,
    ScanComparison,
    ScanSummary,
    SlotCandidate,
)
from book_ocr.recovery.identity.match import Identity, run_identity
from book_ocr.recovery.multiscan.align import Alignment, Slot, align
from book_ocr.recovery.multiscan.constants import USE_SHARE
from book_ocr.recovery.multiscan.groups import Candidate
from book_ocr.recovery.multiscan.profile import PageProfile, ScanProfile, profile_scan
from book_ocr.recovery.multiscan.ranges import missing_arabic, printed_ranges
from book_ocr.recovery.multiscan.rank import Ranked, rank
from book_ocr.recovery.multiscan.recommend import recommend
from book_ocr.recovery.multiscan.relations import relate_scans
from book_ocr.recovery.multiscan.results import resolve_run, unique_labels
from book_ocr.recovery.publication.vault.load import load_book


@dataclass(frozen=True, slots=True)
class Compared:
    """The record, and the profiles and slots it was built from, for a merge to reuse."""

    record: ScanComparison
    profiles: tuple[ScanProfile, ...]
    alignment: Alignment
    ranked: tuple[Ranked, ...]


def compare_results(results: Sequence[Path], labels: Sequence[str] = ()) -> Compared:
    """Profile each result's run, align the pages, rank every slot, and recommend."""
    if len(results) < 2:
        raise ValueError("a comparison needs at least two results")
    runs = [resolve_run(result) for result in results]
    if len({run.resolve() for run in runs}) != len(runs):
        raise ValueError("the same run is named twice")
    names = list(labels) or [_source_name(run) for run in runs]
    if len(names) != len(runs):
        raise ValueError("give one label per result")
    loaded = [load_book(run) for run in runs]
    profiles = tuple(
        profile_scan(run, label, book)
        for run, label, book in zip(runs, unique_labels(names), loaded, strict=True)
    )
    identities = tuple(run_identity(run, book) for run, book in zip(runs, loaded, strict=True))
    return compare_profiles(profiles, identities)


def compare_profiles(profiles: Sequence[ScanProfile], identities: Sequence[Identity]) -> Compared:
    """Align, rank, and relate scans already profiled and identified, in the same order."""
    if len(identities) != len(profiles):
        raise ValueError("give one identity per scan")
    alignment = align(list(profiles))
    order = preference(profiles)
    ranked = tuple(rank(slot, order) for slot in alignment.slots)
    slots = [
        _slot(position, slot, ranking)
        for position, (slot, ranking) in _enumerate(alignment, ranked)
    ]
    summaries = [
        _summary(index, profile, identities[index].record, alignment, ranked)
        for index, profile in enumerate(profiles)
    ]
    relations = relate_scans(identities)
    record = ScanComparison(
        schema_id=COMPARISON_SCHEMA_ID,
        schema_version=MULTISCAN_SCHEMA_VERSION,
        kind="book-ocr-scan-comparison",
        scans=summaries,
        slots=slots,
        conflicts=list(alignment.conflicts),
        missing_everywhere=missing_arabic(
            int(slot.printed)
            for slot in alignment.slots
            if slot.scheme == "arabic" and slot.printed
        ),
        relations=relations,
        recommendation=recommend(summaries, alignment, ranked, USE_SHARE, relations),
    )
    return Compared(record, tuple(profiles), alignment, ranked)


def preference(profiles: Sequence[ScanProfile]) -> list[int]:
    """Scan indexes by fewest uncertain spans per content word, then fewest failed pages."""

    def key(index: int) -> tuple[float, int, int]:
        pages = profiles[index].pages
        words = sum(page.words for page in pages)
        uncertain = sum(page.uncertain for page in pages)
        return (uncertain / words if words else float("inf"), sum(p.failed for p in pages), index)

    return sorted(range(len(profiles)), key=key)


def _enumerate(
    alignment: Alignment, ranked: tuple[Ranked, ...]
) -> list[tuple[int, tuple[Slot, Ranked]]]:
    return list(enumerate(zip(alignment.slots, ranked, strict=True)))


def _source_name(run: Path) -> str:
    from book_ocr.recovery.pipeline.config import read_config

    return Path(read_config(run).source.original_path).stem


def _slot(position: int, slot: Slot, ranking: Ranked) -> ComparisonSlot:
    return ComparisonSlot(
        slot_id=slot.slot_id,
        position=position,
        printed=slot.printed,
        scheme=slot.scheme,
        candidates=[_candidate(candidate) for candidate in slot.candidates],
        winner=ranking.winner,
        decided=ranking.decided,
        reason=ranking.reason,
    )


def _candidate(candidate: Candidate) -> SlotCandidate:
    page = candidate.page
    return SlotCandidate(
        scan=candidate.scan,
        pdf_page=page.pdf_page,
        copy_of=page.copy_of,
        failed=page.failed,
        coverage=page.coverage,
        words=page.words,
        uncertain=page.uncertain,
        defects=list(page.defects),
    )


def _summary(
    index: int,
    profile: ScanProfile,
    record: DocumentIdentity,
    alignment: Alignment,
    ranked: tuple[Ranked, ...],
) -> ScanSummary:
    identity = {
        "scan": index,
        "label": profile.label,
        "run_dir": str(profile.run_dir),
        "source_sha256": profile.config.source.sha256,
        "citation": record.citation,
        "identity_level": record.level,
        "open_review_items": profile.open_review_items,
    }
    counts = _page_counts(profile.pages) | _slot_counts(index, alignment, ranked)
    return ScanSummary.model_validate(identity | counts)


def _page_counts(pages: tuple[PageProfile, ...]) -> dict[str, object]:
    """What a scan's own pages show: size, defects, words, and uncertain spans."""
    words = sum(page.words for page in pages)
    uncertain = sum(page.uncertain for page in pages)
    return {
        "pdf_pages": len(pages),
        "duplicates": sum(page.copy_of is not None for page in pages),
        "failed_pages": sum(page.failed for page in pages),
        "blank_pages": sum("blank" in page.defects or page.coverage == "blank" for page in pages),
        "dark_pages": sum("dark" in page.defects for page in pages),
        "partial_pages": sum("partial" in page.defects for page in pages),
        "turned_pages": sum("turned" in page.defects for page in pages),
        "content_words": words,
        "uncertain_spans": uncertain,
        "uncertain_per_1000_words": round(1000 * uncertain / words, 2) if words else 0.0,
    }


def _slot_counts(index: int, alignment: Alignment, ranked: tuple[Ranked, ...]) -> dict[str, object]:
    """How a scan fares against the others: slots it holds, lacks, holds alone, wins, ties."""
    pairs = list(zip(alignment.slots, ranked, strict=True))
    held = [(slot, rk) for slot, rk in pairs if index in slot.scans()]
    lacking = [slot for slot in alignment.slots if index not in slot.scans()]
    unique = [slot for slot, _ in held if slot.scans() == {index}]
    contested = [rk for slot, rk in held if len(slot.scans()) > 1 and index in rk.leaders]
    return {
        "slots_held": len(held),
        "shared_slots": sum(len(slot.scans()) > 1 for slot, _ in held),
        **_lacks(lacking),
        "unique_slots": len(unique),
        "unique_content_slots": sum(slot.has_content(index) for slot in unique),
        "wins": sum(rk.decided for rk in contested),
        "ties": sum(not rk.decided for rk in contested),
    }


def _lacks(lacking: list[Slot]) -> dict[str, object]:
    numbered = [slot for slot in lacking if slot.printed is not None]
    unnumbered = [slot for slot in lacking if slot.printed is None]
    return {
        "lacks": printed_ranges(numbered),
        "lacks_unnumbered": sum(slot.has_content() for slot in unnumbered),
    }
