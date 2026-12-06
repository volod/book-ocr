"""Check a queue against its recovery inputs and detect changes during review."""

from collections.abc import Iterator
from pathlib import Path

from book_ocr.contracts.review import ReviewQueue
from book_ocr.contracts.run import BookOcrRunConfig
from book_ocr.recovery.document.structure.io import structure_path
from book_ocr.recovery.ledger.manifest import manifest_path
from book_ocr.recovery.pipeline.cache import page_dir
from book_ocr.recovery.pipeline.constants import BLOCKS_FILENAME, CONFIG_FILENAME, READING_FILENAME
from book_ocr.recovery.pipeline.ranges import page_id
from book_ocr.recovery.recognition.hybrid import HYBRID_STAGE
from book_ocr.recovery.resolve.constants import OVERLAY_FILENAME, RESOLVED_FILENAME
from book_ocr.recovery.review.advisory.taxonomy import taxonomy_review_inputs
from book_ocr.recovery.review.build import current_review_queue
from book_ocr.recovery.review.decide import reviewer_edit_id
from book_ocr.recovery.review.files import reviewer_edits
from book_ocr.recovery.review.spans.coverage import COVERAGE_STAGES
from book_ocr.recovery.stages.render import PAGE_IMAGE_FILENAME, RENDER_STAGE

_REBUILD = "Close the worksheet and rebuild with book-ocr review-queue build."


class StaleQueue(ValueError):
    """The worksheet can no longer safely write to this queue."""


def require_current(run_dir: Path, config: BookOcrRunConfig, queue: ReviewQueue) -> None:
    try:
        expected = current_review_queue(run_dir, config, queue.recognition_cross_check)
    except (OSError, ValueError) as exc:
        raise StaleQueue(f"Stale review queue. {exc} {_REBUILD}") from exc
    if queue.source_sha256 != expected.source_sha256 or not _matches(run_dir, queue, expected):
        raise StaleQueue(f"Stale review queue. {_REBUILD}")


def _matches(run_dir: Path, queue: ReviewQueue, expected: ReviewQueue) -> bool:
    if (
        queue.taxonomy != expected.taxonomy
        or queue.recognition != expected.recognition
        or len(queue.entries) != len(expected.entries)
    ):
        return False
    edits = {edit.edit_id: edit for edit in reviewer_edits(run_dir)}
    for saved, derived in zip(queue.entries, expected.entries, strict=True):
        if saved == derived:
            continue
        if saved.model_copy(update={"verdict": derived.verdict}) != derived:
            return False
        edit = edits.get(reviewer_edit_id(saved.entry_id))
        # After re-deciding an orphan, the old overlay still records the original refusal.
        if not (
            saved.priors
            and saved.verdict
            and edit is not None
            and (edit.anchor, edit.raw_text, edit.evidence)
            == (saved.anchor, saved.raw_text, saved.verdict)
        ):
            return False
    return True


def review_inputs(
    run_dir: Path, config: BookOcrRunConfig, source: Path, *, cross_check: bool
) -> Iterator[Path]:
    """The files and stage presence that determine the current entries and crops."""
    yield run_dir / CONFIG_FILENAME
    yield manifest_path(run_dir)
    yield source
    yield from taxonomy_review_inputs(run_dir)
    if cross_check:
        yield structure_path(run_dir)
    for number in config.pages:
        base = page_dir(run_dir, page_id(number, config.source.page_count))
        yield base / BLOCKS_FILENAME
        yield base / RESOLVED_FILENAME
        yield base / OVERLAY_FILENAME
        yield base / RENDER_STAGE / PAGE_IMAGE_FILENAME
        yield base / HYBRID_STAGE
        for stage in COVERAGE_STAGES:
            yield base / stage / READING_FILENAME


def stamp(path: Path) -> tuple[int, int, int, int] | None:
    try:
        info = path.stat()
    except FileNotFoundError:
        return None
    return info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns
