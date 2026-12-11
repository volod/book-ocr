"""`book-ocr render`: an Obsidian vault from a run's ledger and structure."""

import json
from pathlib import Path

import typer
from kn_ontology.vault.metadata import OntologyProfile

from book_ocr.cli import book_app
from book_ocr.recovery.pipeline.constants import METADATA_DIRNAME, SOURCE_POLICY_SYMLINK
from book_ocr.recovery.publication.vault.constants import (
    REFERENCE_REPORT_FILENAME,
    SECTION_CHAR_CAP,
)


@book_app.command("render")
def render_cmd(
    run_dir: Path = typer.Argument(..., help="a book-ocr run with a document structure"),
    output: Path | None = typer.Option(
        None,
        "--output",
        help="vault directory; default vault/<slug> inside the run",
    ),
    source_policy: str = typer.Option(
        SOURCE_POLICY_SYMLINK, "--source-policy", help="copy, symlink, or reference"
    ),
    page_fallback: bool = typer.Option(
        False, "--page-fallback", help="also link a rendered image of each PDF page"
    ),
    section_cap: int = typer.Option(
        SECTION_CHAR_CAP, "--section-cap", min=200, help="split a section past this many characters"
    ),
    slug: str | None = typer.Option(
        None, "--slug", help="ASCII vault name; default is the citation's folder name"
    ),
    reference_grammar: Path | None = typer.Option(
        None,
        "--reference-grammar",
        help="YAML reference grammar; the default is the handbook grammar",
    ),
    candidate_config: Path | None = typer.Option(
        None, "--candidate-config", help="YAML of enabled term types and reference labels"
    ),
    ontology_profile: OntologyProfile | None = typer.Option(
        None, "--ontology-profile", help="add one Obsidian ontology metadata profile"
    ),
) -> None:
    """Render the reading vault. Prints the vault path and no recovered text."""
    from book_ocr.recovery.publication.vault.build import RenderOptions, build_vault

    try:
        dest = build_vault(
            run_dir,
            RenderOptions(
                output=output,
                source_policy=source_policy,
                page_fallback=page_fallback,
                section_cap=section_cap,
                slug=slug,
                reference_grammar=reference_grammar,
                candidate_config=candidate_config,
                ontology_profile=ontology_profile,
            ),
        )
    except (OSError, ValueError) as exc:
        typer.echo(f"[error] {exc}", err=True)
        raise typer.Exit(code=2) from exc
    typer.echo(f"[book-ocr] vault -> {dest}")
    typer.echo(_citation_line(run_dir))
    typer.echo(_reference_line(dest))
    _validate(dest)


def _citation_line(run_dir: Path) -> str:
    from book_ocr.recovery.identity.record import read_identity

    identity = read_identity(run_dir)
    return f"[book-ocr] citation: {identity.citation if identity is not None else '(none)'}"


def _reference_line(dest: Path) -> str:
    path = dest / METADATA_DIRNAME / REFERENCE_REPORT_FILENAME
    payload = json.loads(path.read_text(encoding="utf-8"))
    return (
        "[book-ocr] references "
        f"resolved={_total(payload.get('resolved'))} "
        f"ambiguous={_total(payload.get('ambiguous'))} "
        f"unresolved={_total(payload.get('unresolved'))}"
    )


def _total(raw: object) -> int:
    if not isinstance(raw, dict):
        return 0
    return sum(value for value in raw.values() if isinstance(value, int))


def _validate(dest: Path) -> None:
    from book_ocr.recovery.publication.validate import validate_book

    try:
        report = validate_book(dest)
    except (OSError, ValueError) as exc:
        typer.echo(f"[error] {exc}", err=True)
        raise typer.Exit(code=2) from exc
    state = "ok" if report.ok else "failed"
    typer.echo(f"[book-ocr] validate {state}")
    for finding in report.findings:
        typer.echo(f"[book-ocr] {finding.file}: {finding.check}: {finding.detail}", err=True)
    if not report.ok:
        raise typer.Exit(code=1)
