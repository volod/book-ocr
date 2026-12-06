"""Build and validate a cross-book Obsidian vault."""

from pathlib import Path

import typer

from book_ocr.cli import book_app


@book_app.command("corpus-graph")
def corpus_graph_cmd(
    vaults: list[Path] = typer.Argument(..., help="two or more standalone book-ocr vaults"),
    output: Path | None = typer.Option(
        None, "--out", help="corpus vault directory; defaults to DATA_DIR/book-ocr/corpus"
    ),
    decisions: Path | None = typer.Option(
        None, "--decisions", help="JSON file of explicit reviewer memberships"
    ),
) -> None:
    """Publish a corpus vault and corpus-graph.json."""
    from book_ocr.knowledge.corpus.build import build_corpus, default_corpus_directory

    dest = output or default_corpus_directory()
    try:
        graph = build_corpus(vaults, dest, decisions=decisions)
    except (OSError, ValueError) as exc:
        typer.echo(f"[error] {exc}", err=True)
        raise typer.Exit(code=2) from exc
    typer.echo(f"[book-ocr] corpus {len(graph.books)} book(s), {len(graph.hubs)} hub(s) -> {dest}")
