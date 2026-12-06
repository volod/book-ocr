"""The term-candidates command."""

from pathlib import Path

import typer

from book_ocr.cli import book_app
from book_ocr.recovery.publication.vault.constants import SECTION_CHAR_CAP


@book_app.command("term-candidates")
def term_candidates_cmd(
    run_dir: Path = typer.Argument(..., help="a book-ocr run with a document structure"),
    out: Path | None = typer.Option(
        None, "--out", help="artifact path; default is ontology/term-candidates.json in the run"
    ),
    candidate_config: Path | None = typer.Option(
        None, "--candidate-config", help="YAML of enabled types and reference labels"
    ),
    section_cap: int = typer.Option(
        SECTION_CHAR_CAP, "--section-cap", min=200, help="section cap used by the vault and corpus"
    ),
    slug: str | None = typer.Option(None, "--slug", help="ASCII book name used by the vault"),
    reference_grammar: Path | None = typer.Option(
        None, "--reference-grammar", help="YAML grammar used by the vault and corpus"
    ),
) -> None:
    """Publish printed term and entity proposals for review."""
    from book_ocr.knowledge.candidates.build import build_term_candidates, write_term_candidates
    from book_ocr.knowledge.candidates.config import load_candidate_config
    from book_ocr.knowledge.core.layout import CANDIDATES_RELATIVE

    try:
        record = build_term_candidates(
            run_dir,
            config=load_candidate_config(candidate_config),
            section_cap=section_cap,
            slug=slug,
            reference_grammar=reference_grammar,
        )
        path = write_term_candidates(
            record, out if out is not None else run_dir / CANDIDATES_RELATIVE
        )
    except (OSError, ValueError) as exc:
        typer.echo(f"[error] {exc}", err=True)
        raise typer.Exit(code=2) from exc
    typer.echo(f"[book-ocr] {len(record.candidates)} term candidate occurrence(s) -> {path}")
