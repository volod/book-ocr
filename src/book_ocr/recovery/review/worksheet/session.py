"""Read-only browsing and single-entry decisions for a finished recovery run."""

from pathlib import Path
from secrets import token_urlsafe
from threading import Lock
from typing import Literal

import pymupdf
from pydantic import Field

from book_ocr.contracts.base import StrictRow
from book_ocr.contracts.recognition_review import RecognitionReviewEntry
from book_ocr.contracts.review import ReviewItem, TaxonomyReviewEntry
from book_ocr.knowledge.taxonomy.decisions import mapping_decisions_path
from book_ocr.recovery.pipeline.config import read_config
from book_ocr.recovery.pipeline.report import refresh_review_report
from book_ocr.recovery.pipeline.source import stored_source_path, verify_source
from book_ocr.recovery.resolve.constants import REVIEW_DIRNAME
from book_ocr.recovery.resolve.io import decisions_path
from book_ocr.recovery.review.advisory.recognition import apply_flag_decision, flag_decisions_path
from book_ocr.recovery.review.advisory.taxonomy import apply_mapping_decision
from book_ocr.recovery.review.constants import ENTER_TEXT
from book_ocr.recovery.review.decide import apply_review_decision
from book_ocr.recovery.review.freshness import StaleQueue, require_current, review_inputs, stamp
from book_ocr.recovery.review.io import queue_path, read_queue
from book_ocr.recovery.review.lock import review_lock

_ENTRY_FIELDS = {
    "entry_id",
    "pdf_page",
    "kind",
    "reason",
    "classes",
    "raw_text",
    "candidate",
    "priors",
    "verdict",
    "block_present",
}


class DecisionRequest(StrictRow):
    entry_id: str = Field(min_length=1)
    revision: str = Field(min_length=1)
    action: Literal[
        "accept-raw",
        "accept-candidate",
        "enter-text",
        "mark-illegible",
        "accept-mapping",
        "reject-mapping",
        "confirm-flag",
        "reject-flag",
    ]
    text: str = ""


class QueueWorksheet:
    """One validated view over the queue. Other writers invalidate the view."""

    def __init__(
        self,
        run_dir: Path,
        sample: Path | None = None,
        *,
        taxonomy_only: bool = False,
        recognition_only: bool = False,
    ) -> None:
        self._lock = Lock()
        self.run_dir = run_dir.resolve()
        config = read_config(self.run_dir)
        self.queue_path = queue_path(self.run_dir)
        self.decisions_path = decisions_path(self.run_dir)
        self.source = stored_source_path(self.run_dir, config.source)
        self._records = self._read_record_stamps()
        self.queue = read_queue(self.queue_path)
        self._inputs = tuple(
            review_inputs(
                self.run_dir, config, self.source, cross_check=self.queue.recognition_cross_check
            )
        )
        self._input_stamps = self._read_input_stamps()
        self._rebuild_required = False
        require_current(self.run_dir, config, self.queue)
        verify_source(self.run_dir, config.source)
        self._ensure_current()
        self.items = self.queue.work_items()
        self.indices = _select(self.items, sample, taxonomy_only, recognition_only)
        self._positions = {
            self.items[index].entry_id: position for position, index in enumerate(self.indices)
        }
        self.revision = token_urlsafe()

    def _read_input_stamps(self) -> tuple[object, ...]:
        return tuple(stamp(path) for path in self._inputs)

    def _read_record_stamps(self) -> tuple[object, ...]:
        return (
            stamp(self.queue_path),
            stamp(self.decisions_path),
            stamp(mapping_decisions_path(self.run_dir)),
            stamp(flag_decisions_path(self.run_dir)),
        )

    def _ensure_current(self) -> None:
        if self._rebuild_required:
            raise StaleQueue(
                "An accepted mapping can change recognition flags. "
                "Close the worksheet and rebuild with book-ocr review-queue build."
            )
        if (
            self._records != self._read_record_stamps()
            or self._input_stamps != self._read_input_stamps()
        ):
            raise StaleQueue("Stale review queue. Reopen the worksheet after recovery or review.")

    def _entry(self, position: int) -> ReviewItem:
        if not 0 <= position < len(self.indices):
            raise KeyError(position)
        return self.items[self.indices[position]]

    def state(self, position: int | None = None) -> dict[str, object]:
        with self._lock:
            self._ensure_current()
            return self._state(position)

    def _state(self, position: int | None, *, advance: bool = False) -> dict[str, object]:
        pending = [slot for slot, index in enumerate(self.indices) if not self.items[index].verdict]
        total = len(self.indices)
        next_pending = _next_pending(pending, position)
        if advance and next_pending is not None:
            position = next_pending
        if position is None and total:
            position = pending[0] if pending else 0
        entry = self._entry(position) if position is not None else None
        return {
            "revision": self.revision,
            "total": total,
            "pending": len(pending),
            "position": position,
            "next_pending": _next_pending(pending, position),
            "entry": self._view(position, entry) if position is not None and entry else None,
        }

    def _view(self, position: int, entry: ReviewItem) -> dict[str, object]:
        if isinstance(entry, TaxonomyReviewEntry):
            view = entry.model_dump(mode="json", include={"mapping", "scheme"})
            view.update(entry_id=entry.entry_id, pdf_page=entry.pdf_page, verdict=entry.verdict)
        elif isinstance(entry, RecognitionReviewEntry):
            view = {
                "recognition": entry.model_dump(mode="json", exclude={"crop", "pdf_link"}),
                "entry_id": entry.entry_id,
                "pdf_page": entry.pdf_page,
                "verdict": entry.verdict,
            }
            if entry.target_page is not None:
                view["target_url"] = f"/page/{position}.pdf?evidence={len(entry.evidence)}"
        else:
            view = entry.model_dump(mode="json", include=_ENTRY_FIELDS)
        return {
            **view,
            "crop_url": f"/crop/{position}" if self._crop_path(entry) is not None else None,
            "page_url": f"/page/{position}.pdf",
        }

    def _crop_path(self, entry: ReviewItem) -> Path | None:
        if entry.crop is None:
            return None
        crop = (self.run_dir / entry.crop).resolve()
        return crop if crop.parent == self.run_dir / REVIEW_DIRNAME and crop.is_file() else None

    def crop(self, position: int) -> bytes:
        with self._lock:
            self._ensure_current()
            path = self._crop_path(self._entry(position))
            if path is None:
                raise FileNotFoundError("Crop unavailable.")
            return path.read_bytes()

    def scanned_page(self, position: int, evidence: int | None = None) -> bytes:
        with self._lock:
            self._ensure_current()
            entry = self._entry(position)
            number = entry.pdf_page
            if evidence is not None:
                number = _evidence_page(entry, evidence)
            page = number - 1
            with pymupdf.open(self.source) as source, pymupdf.open() as output:
                output.insert_pdf(source, from_page=page, to_page=page, links=False, annots=False)
                return bytes(output.tobytes())

    def save(self, request: DecisionRequest) -> dict[str, object]:
        with self._lock, review_lock(self.run_dir):
            return self._save(request)

    def _save(self, request: DecisionRequest) -> dict[str, object]:
        self._ensure_current()
        if request.revision != self.revision:
            raise StaleQueue("A newer worksheet revision exists. Reload before deciding.")
        position = self._positions[request.entry_id]
        entry = self._entry(position)
        if entry.verdict:
            raise StaleQueue("This entry already has a decision. Reload the worksheet.")
        action = f"{ENTER_TEXT}:{request.text}" if request.action == ENTER_TEXT else request.action
        if isinstance(entry, TaxonomyReviewEntry):
            self.queue = apply_mapping_decision(self.run_dir, self.queue, entry.entry_id, action)
            self._rebuild_required = (
                action == "accept-mapping" and self.queue.recognition_cross_check
            )
        elif isinstance(entry, RecognitionReviewEntry):
            self.queue = apply_flag_decision(self.run_dir, self.queue, entry.entry_id, action)
            refresh_review_report(self.run_dir, self.queue)
        else:
            self.queue = apply_review_decision(self.queue_path, self.indices[position], action)
        self.items = self.queue.work_items()
        self.revision = token_urlsafe()
        self._records = self._read_record_stamps()
        result = self._state(position, advance=not self._rebuild_required)
        if self._rebuild_required:
            result["rebuild_required"] = True
        return result


def _next_pending(pending: list[int], position: int | None) -> int | None:
    if not pending:
        return None
    if position is None:
        return pending[0]
    return next(
        (slot for slot in pending if slot > position),
        pending[0] if pending[0] != position else None,
    )


def _evidence_page(entry: ReviewItem, index: int) -> int:
    if isinstance(entry, TaxonomyReviewEntry):
        spans = entry.mapping.evidence
    elif isinstance(entry, RecognitionReviewEntry):
        spans = entry.evidence
        if index == len(spans) and entry.target_page is not None:
            return entry.target_page
    else:
        raise KeyError(index)
    if not 0 <= index < len(spans):
        raise KeyError(index)
    return spans[index].pdf_page


def _select(
    items: list[ReviewItem], sample: Path | None, taxonomy_only: bool, recognition_only: bool
) -> tuple[int, ...]:
    if taxonomy_only and recognition_only:
        raise ValueError("choose either taxonomy mappings or recognition flags")
    indices = tuple(
        index
        for index, item in enumerate(items)
        if (not taxonomy_only or isinstance(item, TaxonomyReviewEntry))
        and (not recognition_only or isinstance(item, RecognitionReviewEntry))
    )
    if sample is None:
        return indices
    ids = [line.strip() for line in sample.read_text(encoding="utf-8").splitlines() if line.strip()]
    selected = set(ids)
    if not selected or len(selected) != len(ids):
        raise ValueError("A sample must list distinct queue entry IDs, one per line.")
    unknown = selected - {items[index].entry_id for index in indices}
    if unknown:
        raise ValueError(f"Sample entry is absent from the queue: {min(unknown)}")
    return tuple(index for index in indices if items[index].entry_id in selected)
