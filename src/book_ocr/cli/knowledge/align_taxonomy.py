"""The align-taxonomy command."""

from collections import Counter
from pathlib import Path

import typer

from book_ocr.cli import book_app


@book_app.command("align-taxonomy")
def align_taxonomy_cmd(
    run_dir: Path = typer.Argument(..., help="a book-ocr run with a document structure"),
    out: Path | None = typer.Option(
        None, "--out", help="mapping record path; default is ontology/taxonomy-mappings.json"
    ),
    scheme: list[Path] | None = typer.Option(
        None, "--scheme", help="reference scheme YAML manifest (repeat to pin multiple schemes)"
    ),
) -> None:
    """Propose reference taxonomy mappings for the review queue."""
    from book_ocr.knowledge.core.layout import MAPPINGS_RELATIVE
    from book_ocr.knowledge.taxonomy.build import align_taxonomy

    path = out or run_dir / MAPPINGS_RELATIVE
    try:
        record = align_taxonomy(run_dir, scheme or (), output=path)
    except (OSError, ValueError) as exc:
        typer.echo(f"[error] {exc}", err=True)
        raise typer.Exit(code=2) from exc
    counts = Counter(item.state for item in record.mappings)
    typer.echo(
        f"[book-ocr] {len(record.schemes)} scheme(s), {counts['proposed']} proposed, "
        f"{counts['accepted']} accepted, {counts['rejected']} rejected "
        f"-> {path}"
    )
