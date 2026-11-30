"""Read-only browsing and single-entry decisions for a finished recovery run."""

import fcntl
import os
from pathlib import Path
from secrets import token_urlsafe
from threading import Lock
from typing import Literal

import pymupdf
from pydantic import Field

from book_ocr.config import read_config
from book_ocr.contracts.base import StrictRow
from book_ocr.contracts.review import ReviewQueue, ReviewQueueEntry
from book_ocr.resolve.constants import REVIEW_DIRNAME
from book_ocr.resolve.io import decisions_path
from book_ocr.review.constants import ENTER_TEXT
from book_ocr.review.decide import apply_review_decision
from book_ocr.review.freshness import StaleQueue, require_current, review_inputs, stamp
from book_ocr.review.io import queue_path, read_queue
from book_ocr.source import stored_source_path, verify_source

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
    action: Literal["accept-raw", "accept-candidate", "enter-text", "mark-illegible"]
    text: str = ""


class QueueWorksheet:
    """One validated view over the queue. Other writers invalidate the view."""

    def __init__(self, run_dir: Path, sample: Path | None = None) -> None:
        self._lock = Lock()
        self.run_dir = run_dir.resolve()
        config = read_config(self.run_dir)
        self.queue_path = queue_path(self.run_dir)
        self.decisions_path = decisions_path(self.run_dir)
        self.source = stored_source_path(self.run_dir, config.source)
        self._inputs = tuple(review_inputs(self.run_dir, config, self.source))
        self._input_stamps = self._read_input_stamps()
        self._records = self._read_record_stamps()
        self.queue = read_queue(self.queue_path)
        require_current(self.run_dir, config, self.queue)
        verify_source(self.run_dir, config.source)
        self._ensure_current()
        self.indices = _select(self.queue, sample)
        self._positions = {
            self.queue.entries[index].entry_id: position
            for position, index in enumerate(self.indices)
        }
        self.revision = token_urlsafe()

    def _read_input_stamps(self) -> tuple[object, ...]:
        return tuple(stamp(path) for path in self._inputs)

    def _read_record_stamps(self) -> tuple[object, ...]:
        return stamp(self.queue_path), stamp(self.decisions_path)

    def _ensure_current(self) -> None:
        if (
            self._records != self._read_record_stamps()
            or self._input_stamps != self._read_input_stamps()
        ):
            raise StaleQueue("Stale review queue. Reopen the worksheet after recovery or review.")

    def _entry(self, position: int) -> ReviewQueueEntry:
        if not 0 <= position < len(self.indices):
            raise KeyError(position)
        return self.queue.entries[self.indices[position]]

    def state(self, position: int | None = None) -> dict[str, object]:
        with self._lock:
            self._ensure_current()
            return self._state(position)

    def _state(self, position: int | None, *, advance: bool = False) -> dict[str, object]:
        pending = [
            slot for slot, index in enumerate(self.indices) if not self.queue.entries[index].verdict
        ]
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

    def _view(self, position: int, entry: ReviewQueueEntry) -> dict[str, object]:
        return {
            **entry.model_dump(mode="json", include=_ENTRY_FIELDS),
            "crop_url": f"/crop/{position}" if self._crop_path(entry) is not None else None,
            "page_url": f"/page/{position}.pdf",
        }

    def _crop_path(self, entry: ReviewQueueEntry) -> Path | None:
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

    def scanned_page(self, position: int) -> bytes:
        with self._lock:
            self._ensure_current()
            page = self._entry(position).pdf_page - 1
            with pymupdf.open(self.source) as source, pymupdf.open() as output:
                output.insert_pdf(source, from_page=page, to_page=page, links=False, annots=False)
                return bytes(output.tobytes())

    def save(self, request: DecisionRequest) -> dict[str, object]:
        with self._lock:
            # Serialize worksheet processes without adding a record to the run.
            directory = os.open(self.queue_path.parent, os.O_RDONLY | os.O_DIRECTORY)
            try:
                fcntl.flock(directory, fcntl.LOCK_EX)
                return self._save(request)
            finally:
                os.close(directory)

    def _save(self, request: DecisionRequest) -> dict[str, object]:
        self._ensure_current()
        if request.revision != self.revision:
            raise StaleQueue("A newer worksheet revision exists. Reload before deciding.")
        position = self._positions[request.entry_id]
        if self._entry(position).verdict:
            raise StaleQueue("This entry already has a decision. Reload the worksheet.")
        action = f"{ENTER_TEXT}:{request.text}" if request.action == ENTER_TEXT else request.action
        self.queue = apply_review_decision(self.queue_path, self.indices[position], action)
        self.revision = token_urlsafe()
        self._records = self._read_record_stamps()
        return self._state(position, advance=True)


def _next_pending(pending: list[int], position: int | None) -> int | None:
    if not pending:
        return None
    if position is None:
        return pending[0]
    return next(
        (slot for slot in pending if slot > position),
        pending[0] if pending[0] != position else None,
    )


def _select(queue: ReviewQueue, sample: Path | None) -> tuple[int, ...]:
    if sample is None:
        return tuple(range(len(queue.entries)))
    ids = [line.strip() for line in sample.read_text(encoding="utf-8").splitlines() if line.strip()]
    selected = set(ids)
    if not selected or len(selected) != len(ids):
        raise ValueError("A sample must list distinct queue entry IDs, one per line.")
    unknown = selected - {entry.entry_id for entry in queue.entries}
    if unknown:
        raise ValueError(f"Sample entry is absent from the queue: {min(unknown)}")
    return tuple(index for index, entry in enumerate(queue.entries) if entry.entry_id in selected)
