"""The package's review summary: queued spans from the run, open markers from the corpus."""

from collections import Counter, defaultdict
from pathlib import Path

from book_ocr.contracts.base import JsonObject
from book_ocr.contracts.markers import MARKER_REASONS
from book_ocr.contracts.package import BookReviewSummary, SummaryPage
from book_ocr.contracts.projection import CITATION_SUFFIX, PdfCitations, RedistributionClass
from book_ocr.contracts.review import ReviewQueue
from book_ocr.recovery.review.io import queue_path, read_queue

_OPEN = ""


def review_summary(
    run_dir: Path, corpus: Path, licence: RedistributionClass, source_sha256: str
) -> BookReviewSummary:
    """Queue size and open entries per page, and the marker tokens the corpus carries."""
    queue = _queue(run_dir, source_sha256)
    queued = Counter(entry.pdf_page for entry in queue.entries)
    open_entries = Counter(entry.pdf_page for entry in queue.entries if entry.verdict == _OPEN)
    markers = _markers(corpus)
    pages = sorted(set(queued) | set(markers))
    rows = [
        SummaryPage(
            pdf_page=page,
            queue_entries=queued[page],
            open_entries=open_entries[page],
            markers=dict(sorted(markers[page].items())),
        )
        for page in pages
    ]
    totals: Counter[str] = Counter()
    for counts in markers.values():
        totals.update(counts)
    return BookReviewSummary(
        source_sha256=source_sha256,
        licence=licence,
        queue_entries=len(queue.entries),
        open_entries=sum(open_entries.values()),
        open_mappings=sum(1 for item in queue.taxonomy if item.verdict == _OPEN),
        open_flags=sum(1 for item in queue.recognition if item.verdict == _OPEN),
        markers=dict(sorted(totals.items())),
        pages=rows,
    )


def _queue(run_dir: Path, source_sha256: str) -> ReviewQueue:
    path = queue_path(run_dir)
    if not path.is_file():
        raise ValueError(f"{run_dir} has no review queue; run `book-ocr review-queue` first")
    queue = read_queue(path)
    if queue.source_sha256 != source_sha256:
        raise ValueError(f"{path} was built from another source; rebuild the review queue")
    return queue


def _markers(corpus: Path) -> dict[int, Counter[str]]:
    found: dict[int, Counter[str]] = defaultdict(Counter)
    for path in sorted(corpus.glob(f"*{CITATION_SUFFIX}")):
        record = PdfCitations.model_validate_json(path.read_bytes())
        for page in record.pages:
            reasons = [_reason(path, row) for block in page.blocks for row in _rows(block)]
            if reasons:
                found[page.page].update(reasons)
    return found


def _rows(block: JsonObject) -> list[object]:
    rows = block.get("markers")
    return list(rows) if isinstance(rows, list) else []


def _reason(path: Path, row: object) -> str:
    reason = row.get("reason") if isinstance(row, dict) else None
    if not isinstance(reason, str) or reason not in MARKER_REASONS:
        raise ValueError(f"{path.name}: a marker row names no known reason")
    return reason
