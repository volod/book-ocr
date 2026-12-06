"""Check a cross-book Obsidian vault."""

from pathlib import Path

import typer

from book_ocr.cli import book_app


@book_app.command("validate-corpus")
def validate_corpus_cmd(
    corpus_dir: Path = typer.Argument(..., help="a published book corpus vault"),
) -> None:
    """Check the corpus graph, hub notes and nested books."""
    from book_ocr.knowledge.corpus.validate import validate_corpus

    try:
        result = validate_corpus(corpus_dir)
    except (OSError, ValueError) as exc:
        typer.echo(f"[error] {exc}", err=True)
        raise typer.Exit(code=2) from exc
    typer.echo(
        f"[book-ocr] corpus validate ok: {len(result.graph.books)} book(s), "
        f"{len(result.graph.hubs)} hub(s), {result.pages} page(s), "
        f"{result.book_links} book link(s), {result.warnings} recovery warning(s)"
    )
