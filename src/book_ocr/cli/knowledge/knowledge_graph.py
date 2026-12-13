"""Publish the native knowledge graph and SKOS Turtle for a run."""

from pathlib import Path

import typer

from book_ocr.cli import book_app
from book_ocr.recovery.publication.vault.constants import SECTION_CAP_FLOOR, SECTION_CHAR_CAP


@book_app.command("knowledge-graph")
def knowledge_graph_cmd(
    run_dir: Path = typer.Argument(..., help="a book-ocr run with a document structure"),
    out: Path | None = typer.Option(None, "--out", help="output directory; default is ontology/"),
    language: str | None = typer.Option(
        None, "--language", help="language tag for printed terms; default is script detection"
    ),
    section_cap: int = typer.Option(
        SECTION_CHAR_CAP, "--section-cap", min=SECTION_CAP_FLOOR, help="reuse the vault section cap"
    ),
    slug: str | None = typer.Option(None, "--slug", help="reuse the vault's ASCII book name"),
    reference_grammar: Path | None = typer.Option(
        None, "--reference-grammar", help="reuse the vault's YAML reference grammar"
    ),
    candidate_config: Path | None = typer.Option(
        None, "--candidate-config", help="reuse the vault's YAML term-type configuration"
    ),
) -> None:
    """Publish graph.json and book.ttl. Prints counts and no recovered text."""
    from book_ocr.knowledge.graph.build import (
        default_graph_directory,
        knowledge_records,
        write_knowledge_graph,
    )

    try:
        records = knowledge_records(
            run_dir,
            language=language,
            section_cap=section_cap,
            slug=slug,
            reference_grammar=reference_grammar,
            candidate_config=candidate_config,
        )
        graph = records.graph
        record, _ = write_knowledge_graph(
            graph, out or default_graph_directory(run_dir), citation=records.citation
        )
    except (OSError, ValueError) as exc:
        typer.echo(f"[error] {exc}", err=True)
        raise typer.Exit(code=2) from exc
    typer.echo(
        f"[book-ocr] knowledge graph {len(graph.nodes)} node(s), "
        f"{len(graph.edges)} edge(s) -> {record.parent}"
    )
