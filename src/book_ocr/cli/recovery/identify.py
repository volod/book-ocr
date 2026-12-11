"""`book-ocr identify` and `book-ocr identify-match`: a result's citation and how results relate."""

from pathlib import Path

import typer

from book_ocr.cli import book_app

_EXIT_REFUSED = 2


@book_app.command("identify")
def identify_cmd(
    result: Path = typer.Argument(..., help="a result: quick-start work dir, merge output, or run"),
    language: str | None = typer.Option(
        None, "--language", help="the book's language tag (default: detected from the text)"
    ),
    model: str | None = typer.Option(
        None, "--model", help="a local Ollama model that proposes the fields the rules miss"
    ),
    adopt: Path | None = typer.Option(
        None, "--adopt", help="copy the bibliographic fields of a result with the same text"
    ),
) -> None:
    """Write the identity record and print the citation."""
    from book_ocr.recovery.identity.adopt import adopt_fields
    from book_ocr.recovery.identity.fields.ollama import FieldModelError, OllamaFieldModel
    from book_ocr.recovery.identity.fields.read import FieldOptions
    from book_ocr.recovery.identity.identify import IdentifyOptions, identify_run
    from book_ocr.recovery.identity.record import identity_path
    from book_ocr.recovery.multiscan.results import resolve_run

    try:
        run_dir = resolve_run(result)
        if adopt is not None:
            relation = adopt_fields(run_dir, adopt)
            typer.echo(f"[book-ocr] adopted the fields of {adopt} ({relation})")
        fields = FieldOptions(model=OllamaFieldModel(model) if model else None)
        done = identify_run(run_dir, IdentifyOptions(language=language, fields=fields))
    except (OSError, ValueError, FieldModelError) as exc:
        typer.echo(f"[error] {exc}", err=True)
        raise typer.Exit(code=_EXIT_REFUSED) from exc
    identity = done.identity
    typer.echo(f"[book-ocr] citation: {identity.citation}")
    typer.echo(
        f"[book-ocr] level {identity.level}; vault folder {identity.folder_name}; "
        f"{identity.text_key.anchors} anchors from {identity.text_key.words} words; "
        f"{len(identity.rejected)} candidates rejected"
    )
    for candidate in identity.rejected:
        typer.echo(f"  rejected {candidate.field}: {candidate.value!r} ({candidate.reason})")
    typer.echo(f"[book-ocr] identity -> {identity_path(run_dir)}")


@book_app.command("identify-match")
def identify_match_cmd(
    results: list[Path] = typer.Argument(..., help="two or more results"),
) -> None:
    """Print how every pair of results relates: same scan, edition, or text, a part, or not."""
    from book_ocr.recovery.identity.constants import KEY_TOKENS
    from book_ocr.recovery.identity.match import match_results

    try:
        pairs = match_results(results)
    except (OSError, ValueError) as exc:
        typer.echo(f"[error] {exc}", err=True)
        raise typer.Exit(code=_EXIT_REFUSED) from exc
    for pair in pairs:
        o = pair.relation.overlap
        jaccard = "-" if o.jaccard is None else f"{o.jaccard:.2f}"
        typer.echo(
            f"[book-ocr] {pair.left.run_dir.name} ~ {pair.right.run_dir.name}: "
            f"{pair.relation.kind} ({pair.relation.reason}; anchor Jaccard {jaccard}, "
            f"{o.shared_tokens} of {KEY_TOKENS} text-key tokens shared)"
        )
        typer.echo(f"  left:  {pair.left.record.citation}")
        typer.echo(f"  right: {pair.right.record.citation}")
