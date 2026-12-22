"""`book-ocr package` and `validate-package`: the knowledge package a consumer imports."""

from pathlib import Path

import typer

from book_ocr.cli import book_app
from book_ocr.recovery.publication.vault.constants import SECTION_CAP_FLOOR, SECTION_CHAR_CAP


@book_app.command("package")
def package_cmd(
    run_dir: Path = typer.Argument(..., help="a book-ocr run with a structure and review queue"),
    out: Path = typer.Option(
        ..., "--out", help="package path: a name ending in .zip writes a ZIP, else a directory"
    ),
    licence: str = typer.Option(
        ...,
        "--licence",
        help="redistribution class the operator declares: redistributable or local-only",
    ),
    language: str | None = typer.Option(
        None, "--language", help="document language; detected from the text when omitted"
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
    """Write the corpus, ontology, SKOS, mappings, graph, and review summary as one package."""
    from book_ocr.knowledge_package.build import write_package
    from book_ocr.knowledge_package.history import load_history

    try:
        result = write_package(
            run_dir,
            out,
            licence,
            language=language,
            section_cap=section_cap,
            slug=slug,
            reference_grammar=reference_grammar,
            candidate_config=candidate_config,
            history=load_history(history) if history is not None else None,
            history_id=history_id,
        )
    except (OSError, ValueError) as exc:
        typer.echo(f"[error] {exc}", err=True)
        raise typer.Exit(code=2) from exc
    state = "unchanged" if result.unchanged else "written"
    typer.echo(
        f"[book-ocr] package {state}: {len(result.manifest.members)} member(s), "
        f"{result.manifest.licence}, package sha256 {result.package_sha256} -> {result.path}"
    )
    if result.archive_sha256 is not None:
        typer.echo(f"[book-ocr] archive sha256 {result.archive_sha256}")
    typer.echo(f"[book-ocr] citation: {result.manifest.identity.citation}")


@book_app.command("validate-package")
def validate_package_cmd(
    path: Path = typer.Argument(..., help="a knowledge package directory or ZIP"),
) -> None:
    """Verify every member against the manifest, its contract, and the declared class."""
    from book_ocr.knowledge_package.verify import PackageError, read_package

    try:
        package = read_package(path)
    except PackageError as exc:
        typer.echo(f"[error] {exc}", err=True)
        raise typer.Exit(code=1) from exc
    except OSError as exc:
        typer.echo(f"[error] {exc}", err=True)
        raise typer.Exit(code=2) from exc
    manifest = package.manifest
    typer.echo(
        f"[book-ocr] package ok: {len(manifest.members)} member(s), {manifest.licence}, "
        f"source {manifest.source.sha256[:12]} "
        f"({manifest.source.run_page_count} of {manifest.source.page_count} pages), "
        f"package sha256 {package.package_sha256}"
    )
    typer.echo(f"[book-ocr] citation: {manifest.identity.citation}")
