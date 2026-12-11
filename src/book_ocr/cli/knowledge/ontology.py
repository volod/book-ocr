"""`book-ocr ontology`: the source-grounded ontology of a run."""

from pathlib import Path

import typer

from book_ocr.cli import book_app
from book_ocr.recovery.publication.vault.constants import SECTION_CHAR_CAP


@book_app.command("ontology")
def ontology_cmd(
    run_dir: Path = typer.Argument(..., help="a book-ocr run with a document structure"),
    out: Path | None = typer.Option(
        None, "--out", help="record to write; default is ontology/ontology.json in the run"
    ),
    section_cap: int = typer.Option(
        SECTION_CHAR_CAP,
        "--section-cap",
        min=200,
        help="the section cap the vault and corpus use, so the evidence anchors agree",
    ),
    slug: str | None = typer.Option(
        None,
        "--slug",
        help="ASCII book name used in vault file paths; default is the citation's folder name",
    ),
    reference_grammar: Path | None = typer.Option(
        None, "--reference-grammar", help="YAML grammar the vault and corpus use"
    ),
) -> None:
    """Publish the ontology record. Prints counts and no recovered text."""
    from book_ocr.knowledge.ontology.build import (
        build_ontology,
        default_path,
        ontology_line,
        write_ontology,
    )

    try:
        record = build_ontology(
            run_dir, section_cap=section_cap, slug=slug, reference_grammar=reference_grammar
        )
        path = write_ontology(record, out if out is not None else default_path(run_dir))
    except (OSError, ValueError) as exc:
        typer.echo(f"[error] {exc}", err=True)
        raise typer.Exit(code=2) from exc
    typer.echo(f"[book-ocr] ontology {ontology_line(record)} -> {path}")
