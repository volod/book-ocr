"""`book-ocr project`: a retrieval corpus from a run's ledger."""

from pathlib import Path

import typer

from book_ocr.cli import book_app
from book_ocr.recovery.publication.vault.constants import SECTION_CHAR_CAP


@book_app.command("project")
def project_cmd(
    run_dir: Path = typer.Argument(..., help="a book-ocr run with a document structure"),
    out: Path = typer.Option(..., "--out", help="corpus directory to write"),
    licence: str = typer.Option(
        ...,
        "--licence",
        help="redistribution class the operator declares: redistributable or local-only",
    ),
    language: str | None = typer.Option(
        None, "--language", help="document language; detected from the text when omitted"
    ),
    section_cap: int = typer.Option(
        SECTION_CHAR_CAP,
        "--section-cap",
        min=200,
        help="split a section past this many characters",
    ),
    slug: str | None = typer.Option(
        None,
        "--slug",
        help="ASCII book name used in vault file paths; default is the citation's folder name",
    ),
    reference_grammar: Path | None = typer.Option(
        None,
        "--reference-grammar",
        help="YAML grammar that replaces the handbook cues; the vault uses the same file",
    ),
    history: Path | None = typer.Option(
        None,
        "--history",
        help="the publication history to continue: an earlier package, or a projection's "
        "publication-history-<sha256>.json; none for a first publication",
    ),
    history_id: str | None = typer.Option(
        None, "--history-id", help="name a new independent history; default book-ocr:main"
    ),
) -> None:
    """Project the ledger for retrieval. Prints counts and no recovered text."""
    from book_ocr.knowledge_package.history import load_history
    from book_ocr.recovery.publication.projection.build import project_corpus

    try:
        result = project_corpus(
            run_dir,
            out,
            licence,
            language=language,
            section_cap=section_cap,
            slug=slug,
            reference_grammar=reference_grammar,
            history=load_history(history) if history is not None else None,
            history_id=history_id,
        )
    except (OSError, ValueError) as exc:
        typer.echo(f"[error] {exc}", err=True)
        raise typer.Exit(code=2) from exc
    typer.echo(
        f"[book-ocr] project {len(result.documents)} document(s), "
        f"{result.revisions} revision(s) -> {result.out_dir}"
    )
    typer.echo(f"[book-ocr] citation: {result.citation}")
