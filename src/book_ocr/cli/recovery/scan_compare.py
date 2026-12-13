"""`book-ocr scan-compare`: align recovered scans of one edition and recommend one or a merge."""

from pathlib import Path

import typer

from book_ocr.cli import book_app

_EXIT_REFUSED = 2


@book_app.command("scan-compare")
def scan_compare_cmd(
    results: list[Path] = typer.Argument(
        ..., help="two or more results: quick-start work dirs, merge outputs, or run dirs"
    ),
    out_dir: Path | None = typer.Option(
        None,
        "--out",
        help="where to write scan-comparison.json and .md "
        "(default: $DATA_DIR/book-ocr/scan-compare-<UTC time>)",
    ),
    labels: list[str] = typer.Option(
        [], "--label", help="a name per result, in order (default: each source PDF's name)"
    ),
) -> None:
    """Compare page by page, print the recommendation, and write the report."""
    from book_ocr.recovery.multiscan.compare import compare_results
    from book_ocr.recovery.multiscan.report import write_comparison

    try:
        compared = compare_results(results, labels)
    except (OSError, ValueError) as exc:
        typer.echo(f"[error] {exc}", err=True)
        raise typer.Exit(code=_EXIT_REFUSED) from exc
    record = compared.record
    target = out_dir if out_dir is not None else _default_out()
    payload, markdown = write_comparison(record, target)
    for scan in record.scans:
        typer.echo(f"[book-ocr] {scan.label}: {scan.citation} (level {scan.identity_level})")
    for row in record.relations:
        left, right = record.scans[row.scan].label, record.scans[row.other_scan].label
        typer.echo(f"[book-ocr] {left} / {right}: {row.relation} ({row.reason})")
    for scan in record.scans:
        typer.echo(
            f"[book-ocr] {scan.label}: {scan.pdf_pages} PDF pages, {scan.slots_held} edition "
            f"pages, {scan.duplicates} held twice, lacks {', '.join(scan.lacks) or 'none'}, "
            f"{scan.uncertain_per_1000_words} uncertain per 1000 words, "
            f"{scan.wins} won, {scan.ties} tied"
        )
    typer.echo(f"[book-ocr] recommendation: {record.recommendation.summary}")
    typer.echo(f"[book-ocr] report -> {markdown}")
    typer.echo(f"[book-ocr] record -> {payload}")


def _default_out() -> Path:
    from datetime import UTC, datetime

    from book_ocr.recovery.pipeline.constants import METHOD_DIRNAME
    from book_ocr.support.paths import resolve_data_dir

    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    return resolve_data_dir() / METHOD_DIRNAME / f"scan-compare-{stamp}"
