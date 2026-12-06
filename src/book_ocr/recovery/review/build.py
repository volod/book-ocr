"""Build the review queue, its crops, and the page quality manifest for one run."""

import logging
from contextlib import suppress
from pathlib import Path

import numpy as np

from book_ocr.contracts.blocks import Block, PageBlockLedger
from book_ocr.contracts.recognition_review import RecognitionReviewEntry
from book_ocr.contracts.resolve import (
    CorrectionEdit,
    PageCorrectionOverlay,
    PageResolvedText,
    ResolvedBlock,
)
from book_ocr.contracts.review import (
    CoverageStatus,
    QualityManifest,
    QualityPage,
    ReviewQueue,
    ReviewQueueEntry,
    TaxonomyReviewEntry,
)
from book_ocr.contracts.run import BookOcrRunConfig
from book_ocr.knowledge.recognition.check import recognition_cross_check
from book_ocr.knowledge.taxonomy.build import current_alignment
from book_ocr.recovery.pipeline.cache import page_dir
from book_ocr.recovery.pipeline.config import read_config
from book_ocr.recovery.pipeline.ranges import page_id
from book_ocr.recovery.pipeline.report import refresh_review_report
from book_ocr.recovery.resolve.anchor import block_anchor
from book_ocr.recovery.resolve.constants import REVIEW_DIRNAME
from book_ocr.recovery.review.advisory.evidence_crops import with_evidence_crops
from book_ocr.recovery.review.advisory.recognition import flag_rows
from book_ocr.recovery.review.advisory.taxonomy import taxonomy_rows
from book_ocr.recovery.review.crops import crop_filename, review_crop
from book_ocr.recovery.review.files import (
    drop_stale_crops,
    load_page,
    missing_pages,
    pdf_target,
    quality_row,
    queue_documents,
    reviewer_edits,
)
from book_ocr.recovery.review.io import (
    manifest_path,
    queue_path,
    read_queue,
    write_manifest,
    write_queue,
)
from book_ocr.recovery.review.lock import review_lock
from book_ocr.recovery.review.settled import failure_reason, terminal_failure
from book_ocr.recovery.review.spans.classify import page_marks
from book_ocr.recovery.review.spans.coverage import account_page
from book_ocr.recovery.review.spans.gaps import failure_entry, omission_marks
from book_ocr.recovery.review.spans.markers import render_marker, render_passage
from book_ocr.recovery.review.spans.marks import SpanMark

_LOG = logging.getLogger(__name__)
_Prepared = tuple[SpanMark, str, str | None]


def build_review_queue(
    run_dir: Path, *, cross_check: bool | None = None
) -> tuple[ReviewQueue, QualityManifest]:
    """Write the queue, the crops, and the manifest.

    A page whose recognition failed terminally is a page-failure entry. A page
    that has not finished is refused. A blank scan is recorded and not queued.
    """
    config = read_config(run_dir)
    with review_lock(run_dir):
        enabled = config.recognition_cross_check
        if cross_check is not None:
            enabled = cross_check
        elif queue_path(run_dir).is_file():
            # Preserve a prior explicit selection when rebuilding an existing queue.
            with suppress(ValueError):
                enabled = read_queue(queue_path(run_dir)).recognition_cross_check
        queue, manifest = _collect(run_dir, config, enabled, write_crops=True)
        drop_stale_crops(run_dir, {entry.crop for entry in queue.work_items() if entry.crop})
        write_queue(queue_path(run_dir), queue)
        write_manifest(manifest_path(run_dir), manifest)
        refresh_review_report(run_dir, queue)
    _LOG.info("[book-review] %s entries across %s pages", len(queue.entries), len(manifest.pages))
    return queue, manifest


def current_review_queue(run_dir: Path, config: BookOcrRunConfig, cross_check: bool) -> ReviewQueue:
    """Derive the queue from the run without writing crops or review records."""
    queue, _manifest = _collect(run_dir, config, cross_check, write_crops=False)
    return queue


def _collect(
    run_dir: Path, config: BookOcrRunConfig, cross_check: bool, *, write_crops: bool
) -> tuple[ReviewQueue, QualityManifest]:
    edits = reviewer_edits(run_dir)
    link = pdf_target(config.source.stored_path, run_dir)
    pages: list[QualityPage] = []
    entries: list[ReviewQueueEntry] = []
    taxonomy: list[TaxonomyReviewEntry] = []
    recognition: list[RecognitionReviewEntry] = []
    flags, alignment = (
        recognition_cross_check(run_dir) if cross_check else ([], current_alignment(run_dir))
    )
    mappings = taxonomy_rows(alignment, link)
    checks = flag_rows(run_dir, flags, link)
    crop_dir = run_dir / REVIEW_DIRNAME if write_crops else None
    missing: list[str] = []
    for pdf_page in config.pages:
        pid = page_id(pdf_page, config.source.page_count)
        pdf_link = f"{link}#page={pdf_page}"
        loaded = load_page(run_dir, pid)
        if loaded is None:
            if not terminal_failure(run_dir, pid):
                missing.append(pid)
                continue
            failure = failure_entry(
                pid,
                pdf_page,
                pdf_link,
                failure_reason(run_dir, pid),
                run_dir,
                write_crop=write_crops,
            )
            entries.append(failure)
            pages.append(_quality(pid, pdf_page, "failed", [failure]))
            continue
        if not write_crops:
            _check_anchors(*loaded[:2], pid)
        page_entries, coverage = _accounted(*loaded, edits, pdf_link, run_dir, write_crops)
        entries.extend(page_entries)
        taxonomy.extend(
            with_evidence_crops(mappings.get(pdf_page, []), loaded[0], loaded[3], crop_dir)
        )
        recognition.extend(
            with_evidence_crops(checks.get(pdf_page, []), loaded[0], loaded[3], crop_dir)
        )
        pages.append(_quality(pid, pdf_page, coverage, page_entries))
    if missing:
        raise ValueError(f"resolve has not finished for {missing_pages(missing)}")
    return queue_documents(config.source.sha256, entries, pages, taxonomy, cross_check, recognition)


def _check_anchors(ledger: PageBlockLedger, resolved: PageResolvedText, pid: str) -> None:
    anchors = {block.block_id: block_anchor(block) for block in ledger.blocks}
    if anchors != {block.block_id: block.anchor for block in resolved.blocks}:
        raise ValueError(f"{pid} has a ledger newer than its resolution. Resume the run first.")


def _quality(
    page_id: str, pdf_page: int, coverage: CoverageStatus, entries: list[ReviewQueueEntry]
) -> QualityPage:
    return QualityPage(
        page_id=page_id,
        pdf_page=pdf_page,
        coverage=coverage,
        rows=[quality_row(item) for item in entries],
    )


def _accounted(
    ledger: PageBlockLedger,
    resolved: PageResolvedText,
    overlay: PageCorrectionOverlay,
    image: np.ndarray | None,
    edits: list[CorrectionEdit],
    pdf_link: str,
    run_dir: Path,
    write_crops: bool,
) -> tuple[list[ReviewQueueEntry], CoverageStatus]:
    pid = ledger.page_id
    account = account_page(image, ledger, page_dir(run_dir, pid))
    page_entries = _page_entries(
        ledger,
        resolved,
        overlay,
        image,
        edits,
        pdf_link,
        run_dir,
        omission_marks(account, pid, ledger.pdf_page),
        write_crops,
    )
    return page_entries, account.coverage


def _page_entries(
    ledger: PageBlockLedger,
    resolved: PageResolvedText,
    overlay: PageCorrectionOverlay,
    image: np.ndarray | None,
    edits: list[CorrectionEdit],
    pdf_link: str,
    run_dir: Path,
    extra: list[SpanMark],
    write_crops: bool,
) -> list[ReviewQueueEntry]:
    blocks = {block.block_id: block for block in ledger.blocks}
    marks = page_marks(ledger.page_id, blocks, resolved, overlay, edits)
    marks.extend(extra)
    crop_dir = run_dir / REVIEW_DIRNAME if write_crops else None
    prepared = [_prepare(mark, blocks, image, pdf_link, crop_dir) for mark in marks]
    passages = _passages(prepared, {block.block_id: block for block in resolved.blocks})
    return [
        _entry(mark, marker, crop, pdf_link, passages[mark.block_id])
        for mark, marker, crop in prepared
    ]


def _prepare(
    mark: SpanMark,
    blocks: dict[str, Block],
    image: np.ndarray | None,
    pdf_link: str,
    crop_dir: Path | None,
) -> _Prepared:
    crop = _crop(mark, blocks.get(mark.block_id), image, crop_dir)
    return mark, render_marker(mark.kind, pdf_link, mark.block_id, mark.start, mark.end, crop), crop


def _crop(
    mark: SpanMark, block: Block | None, image: np.ndarray | None, crop_dir: Path | None
) -> str | None:
    region = mark.region
    if region is None and block is not None and mark.block_present:
        region = block.region
    if image is None or region is None:
        return None
    return review_crop(image, region, crop_filename(mark.block_id, mark.start, mark.end), crop_dir)


def _passages(prepared: list[_Prepared], resolved: dict[str, ResolvedBlock]) -> dict[str, str]:
    grouped: dict[str, list[tuple[SpanMark, str]]] = {}
    for mark, marker, _crop in prepared:
        grouped.setdefault(mark.block_id, []).append((mark, marker))
    passages: dict[str, str] = {}
    for block_id, items in grouped.items():
        markers = [marker for _mark, marker in items]
        block = resolved.get(block_id)
        passages[block_id] = _passage(block, items) if block is not None else " ".join(markers)
    return passages


def _passage(block: ResolvedBlock, items: list[tuple[SpanMark, str]]) -> str:
    markers = [marker for _mark, marker in items]
    replacements = {
        (mark.start, mark.end): marker for mark, marker in items if mark.reason == "unresolved"
    }
    prefixes = [marker for mark, marker in items if mark.reason != "unresolved"]
    text = render_passage(block, replacements, prefixes)
    return text if text.strip() else " ".join(markers)


def _entry(
    mark: SpanMark, marker: str, crop: str | None, pdf_link: str, rendered: str
) -> ReviewQueueEntry:
    return ReviewQueueEntry(
        entry_id=_entry_id(mark),
        page_id=mark.page_id,
        pdf_page=mark.pdf_page,
        block_id=mark.block_id,
        ordinal=mark.ordinal,
        anchor=mark.anchor,
        kind=mark.kind,
        reason=mark.reason,
        start=mark.start,
        end=mark.end,
        raw_text=mark.raw_text,
        candidate=mark.candidate,
        classes=list(mark.classes),
        marker=marker,
        crop=crop,
        pdf_link=pdf_link,
        rendered=rendered,
        priors=list(mark.priors),
        verdict=mark.verdict,
        block_present=mark.block_present,
        box=_box(mark),
    )


def _entry_id(mark: SpanMark) -> str:
    return crop_filename(mark.block_id, mark.start, mark.end).removesuffix(".png")


def _box(mark: SpanMark) -> list[float]:
    if mark.region is None:
        return []
    return [mark.region.x0, mark.region.y0, mark.region.x1, mark.region.y1]
