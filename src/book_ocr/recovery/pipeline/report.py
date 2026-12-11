"""The processing report: a human-readable skeleton later stages fill in.

It is rendered from the page manifest and the config, never accumulated separately, so it can
never disagree with the ledger. Sections no stage feeds yet say so instead of being omitted.
"""

from contextlib import suppress
from pathlib import Path

from book_ocr.contracts.review import ReviewQueue
from book_ocr.contracts.run import BookOcrRunConfig, BookPageManifest
from book_ocr.recovery.ledger import REUSED
from book_ocr.recovery.ledger.manifest import read_manifest
from book_ocr.recovery.pipeline.config import read_config
from book_ocr.recovery.pipeline.constants import (
    METADATA_DIRNAME,
    PAGE_STATUSES,
    PROCESSING_REPORT_FILENAME,
    STATUS_FAILED,
)
from book_ocr.recovery.review.io import queue_path, read_queue
from book_ocr.support.fsutil import atomic_write_text

_NOT_YET = "Not measured: no stage of this run produces it yet."


def _stage_table(manifest: BookPageManifest) -> list[str]:
    columns = [*PAGE_STATUSES, REUSED]
    lines = ["| Stage | " + " | ".join(columns) + " |", "| --- |" + " --- |" * len(columns)]
    for name in manifest.stage_names:
        counts = manifest.summary.get(name, {})
        lines.append(f"| `{name}` | " + " | ".join(str(counts.get(c, 0)) for c in columns) + " |")
    return lines


def _failures(manifest: BookPageManifest) -> list[str]:
    rows = [
        f"- {page.page_id} (PDF page {page.pdf_page}) `{state.stage}` after {state.attempts} "
        f"attempt(s): {state.error}"
        for page in manifest.pages
        for state in page.stages
        if state.status == STATUS_FAILED
    ]
    return rows or ["None."]


def _review_summary(queue: ReviewQueue | None) -> list[str]:
    if queue is None:
        return [_NOT_YET]
    lines = [f"- OCR review entries at last queue build: {len(queue.entries)}"]
    if queue.recognition_cross_check:
        confirmed = sum(item.verdict == "confirmed" for item in queue.recognition)
        rejected = sum(item.verdict == "rejected" for item in queue.recognition)
        raised = len(queue.recognition)
        lines.append(
            f"- Recognition cross-check: {raised} raised, {confirmed} confirmed, "
            f"{rejected} rejected, {raised - confirmed - rejected} pending"
        )
    else:
        lines.append("- Recognition cross-check: off")
    return lines


def render_report(
    config: BookOcrRunConfig, manifest: BookPageManifest, queue: ReviewQueue | None = None
) -> str:
    source = config.source
    stages = ", ".join(
        f"`{spec.name}`" + (f" ({spec.model})" if spec.model else "") for spec in config.stages
    )
    lines = [
        f"# Book recovery run {config.run_id}",
        "",
        "## Source",
        "",
        f"- File: `{Path(source.original_path).name}` ({source.size_bytes} bytes, "
        f"{source.page_count} PDF pages)",
        f"- SHA-256: `{source.sha256}`",
        f"- Held as: {source.policy}",
        "",
        "## Selection",
        "",
        f"- Pages: `{config.pages_spec}` -> {manifest.n_pages} page(s) in batches of "
        f"{config.batch_pages}",
        f"- Stages: {stages}",
        f"- Attempts per stage: at most {config.max_attempts}",
        f"- Reused from: {', '.join([config.reuse_from or 'nothing', *config.reuse_also])}",
        "",
        "## Stage status",
        "",
        *_stage_table(manifest),
        "",
        "## Failed pages",
        "",
        *_failures(manifest),
        "",
        "## Recognition quality",
        "",
        _NOT_YET,
        "",
        "## Review queue",
        "",
        *_review_summary(queue),
        "",
    ]
    return "\n".join(lines)


def write_report(run_dir: Path, config: BookOcrRunConfig, manifest: BookPageManifest) -> Path:
    # Recovery can resume even when the optional derived queue needs rebuilding.
    queue = None
    if queue_path(run_dir).is_file():
        with suppress(ValueError):
            queue = read_queue(queue_path(run_dir))
    return _write(run_dir, config, manifest, queue)


def refresh_review_report(run_dir: Path, queue: ReviewQueue) -> None:
    manifest = read_manifest(run_dir)
    if manifest is not None:
        _write(run_dir, read_config(run_dir), manifest, queue)


def _write(
    run_dir: Path, config: BookOcrRunConfig, manifest: BookPageManifest, queue: ReviewQueue | None
) -> Path:
    path = run_dir / METADATA_DIRNAME / PROCESSING_REPORT_FILENAME
    atomic_write_text(path, render_report(config, manifest, queue))
    return path
