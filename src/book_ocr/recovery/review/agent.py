"""Import explicit, scan-backed agent decisions through the ordinary resolve overlay."""

from pathlib import Path

from book_ocr.contracts.resolve import CorrectionEdit
from book_ocr.recovery.ledger.io import read_ledger
from book_ocr.recovery.pipeline.cache import page_dir
from book_ocr.recovery.pipeline.config import read_config
from book_ocr.recovery.pipeline.constants import BLOCKS_FILENAME
from book_ocr.recovery.pipeline.ranges import page_id
from book_ocr.recovery.resolve.anchor import block_anchor
from book_ocr.recovery.resolve.constants import OVERLAY_FILENAME, RESOLVED_FILENAME
from book_ocr.recovery.resolve.io import (
    decisions_path,
    read_decisions,
    read_overlay,
    read_resolved,
    write_decisions,
)
from book_ocr.recovery.resolve.primary import resolved_reading
from book_ocr.recovery.review.files import reviewer_edits
from book_ocr.recovery.review.lock import review_lock


def _validate(directory: Path, edit: CorrectionEdit, digest: str) -> None:
    if not edit.source.startswith(f"agent:{digest}:") or not edit.source.split(":", 2)[2].strip():
        raise ValueError("expected agent:<source SHA-256>:<reviewer> attribution")
    if not edit.edit_id.startswith("agent:") or not edit.evidence.strip():
        raise ValueError("agent edit needs an agent: id and visual evidence")
    ledger = read_ledger(directory / BLOCKS_FILENAME)
    page = read_resolved(directory / RESOLVED_FILENAME)
    raw = next((b for b in ledger.blocks if b.block_id == edit.block_id), None)
    block = next((b for b in page.blocks if b.block_id == edit.block_id), None)
    if (
        raw is None
        or block is None
        or block.anchor != edit.anchor
        or block_anchor(raw) != edit.anchor
    ):
        raise ValueError(f"missing or stale block: {edit.block_id}")
    reading = resolved_reading(raw, block)
    if (
        reading is None
        or reading.text != block.primary_text
        or not edit.raw_text
        or reading.text[edit.start : edit.end] != edit.raw_text
    ):
        raise ValueError(f"stale primary slice: {edit.edit_id}")


def import_agent_edits(run_dir: Path, proposal: Path) -> int:
    """Refuse conflicts atomically. A replay of the exact same edit does nothing."""
    config = read_config(run_dir)
    pages = {page_id(n, config.source.page_count) for n in config.pages}
    batch = read_decisions(proposal)
    with review_lock(run_dir):
        previous = reviewer_edits(run_dir)
        by_id = {edit.edit_id: edit for edit in previous}
        for edit in batch.edits:
            if edit.page_id not in pages:
                raise ValueError("page outside this run")
            _validate(page_dir(run_dir, edit.page_id), edit, config.source.sha256)
            if by_id.get(edit.edit_id) == edit:
                continue
            if edit.edit_id in by_id or any(_overlap(edit, old) for old in by_id.values()):
                raise ValueError(f"conflicting decision: {edit.edit_id}")
            by_id[edit.edit_id] = edit
        added = len(by_id) - len(previous)
        if added:
            write_decisions(
                decisions_path(run_dir), batch.model_copy(update={"edits": list(by_id.values())})
            )
        return added


def _overlap(a: CorrectionEdit, b: CorrectionEdit) -> bool:
    return (
        (a.page_id, a.block_id) == (b.page_id, b.block_id) and a.start < b.end and b.start < a.end
    )


def require_applied(run_dir: Path) -> set[int]:
    """Never certify an imported decision before the page was resolved again."""
    pages: set[int] = set()
    config = read_config(run_dir)
    allowed = {page_id(n, config.source.page_count): n for n in config.pages}
    for edit in reviewer_edits(run_dir):
        if edit.source.startswith("agent:"):
            if edit.page_id not in allowed:
                raise ValueError("agent edit outside the configured pages")
            pages.add(allowed[edit.page_id])
            directory = page_dir(run_dir, edit.page_id)
            _validate(directory, edit, config.source.sha256)
            if edit not in read_overlay(directory / OVERLAY_FILENAME).applied:
                raise ValueError(f"agent decision not applied: {edit.edit_id}. Resume recovery.")
    return pages
