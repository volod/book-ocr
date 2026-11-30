"""`book-ocr review-queue`: markers, crops, the quality manifest, and the review queue."""

from collections import Counter
from pathlib import Path
from typing import Any

import typer
from typer.core import TyperGroup

from book_ocr.cli import book_app
from book_ocr.contracts.review import COVERAGE_STATUSES, TaxonomyReviewEntry
from book_ocr.review.constants import MARKER_KIND_ORDER
from book_ocr.review.io import manifest_path, queue_path


class _QueueGroup(TyperGroup):
    def parse_args(self, ctx: Any, args: list[str]) -> list[str]:
        # Keep the original `review-queue <run-dir>` build form.
        if args and args[0] not in self.commands and args[0] != "--help":
            args = ["build", *args]
        return super().parse_args(ctx, args)


queue_app = typer.Typer(cls=_QueueGroup, no_args_is_help=True, help="Build or review the queue.")
book_app.add_typer(queue_app, name="review-queue")


@queue_app.command("build")
def review_queue_cmd(
    run_dir: Path = typer.Argument(
        ...,
        help="a finished book-ocr run; a terminal page failure is included",
    ),
    cross_check: bool | None = typer.Option(
        None, "--cross-check/--no-cross-check", help="enable or disable advisory recognition flags"
    ),
) -> None:
    """Write the queue for a finished run. An unfinished page is refused."""
    from book_ocr.review.build import build_review_queue

    try:
        queue, manifest = build_review_queue(run_dir, cross_check=cross_check)
    except (OSError, ValueError) as exc:
        typer.echo(f"[error] {exc}", err=True)
        raise typer.Exit(code=2) from exc
    crops = sum(1 for entry in queue.entries if entry.crop)
    typer.echo(f"[book-ocr] review queue {len(queue.entries)} entries, {crops} crops")
    _show_mappings(queue.taxonomy)
    if queue.recognition_cross_check:
        pending = sum(not row.verdict for row in queue.recognition)
        typer.echo(f"[book-ocr]   recognition: {len(queue.recognition)} flags ({pending} pending)")
    counts = Counter(entry.kind for entry in queue.entries)
    for kind in MARKER_KIND_ORDER:
        if kind in counts:
            typer.echo(f"[book-ocr]   {kind}: {counts[kind]}")
    coverage = Counter(page.coverage for page in manifest.pages)
    for name in COVERAGE_STATUSES:
        if coverage[name]:
            typer.echo(f"[book-ocr]   coverage {name}: {coverage[name]}")
    typer.echo(f"[book-ocr] queue -> {queue_path(run_dir)}")
    typer.echo(f"[book-ocr] manifest -> {manifest_path(run_dir)}")


def _show_mappings(rows: list[TaxonomyReviewEntry]) -> None:
    if rows:
        pending = sum(not row.verdict for row in rows)
        crops = sum(bool(row.crop) for row in rows)
        typer.echo(
            f"[book-ocr]   taxonomy: {len(rows)} mappings ({pending} pending), {crops} crops"
        )


@queue_app.command("open")
def open_cmd(
    run_dir: Path = typer.Argument(..., help="a finished run with a current review queue"),
    sample: Path | None = typer.Option(
        None, "--sample", help="text file containing one sampled queue entry ID per line"
    ),
    taxonomy: bool = typer.Option(
        False, "--taxonomy", help="show only reference taxonomy mappings"
    ),
    recognition: bool = typer.Option(False, "--recognition", help="show only recognition flags"),
    port: int = typer.Option(
        8766, "--port", min=0, max=65535, help="local port (0 picks a free port)"
    ),
) -> None:
    """Open the local release review worksheet for one queue."""
    from book_ocr.review.server import serve
    from book_ocr.review.worksheet import QueueWorksheet

    try:
        serve(
            QueueWorksheet(run_dir, sample, taxonomy_only=taxonomy, recognition_only=recognition),
            port,
        )
    except KeyboardInterrupt:
        return
    except (OSError, ValueError) as exc:
        typer.echo(f"[error] {exc}", err=True)
        raise typer.Exit(code=2) from exc
