"""Local multi-scan delivery command."""

from pathlib import Path

import typer

from book_ocr.cli import book_app


@book_app.command("recovery-release")
def recovery_release(result: Path, output: Path | None = None) -> None:
    """Build an offline reading archive from a published merge."""
    from book_ocr.recovery.multiscan.release.build import build_release

    try:
        path = build_release(result, output or result / "recovery.zip")
    except (OSError, ValueError, RuntimeError) as error:
        typer.echo(f"[error] {error}", err=True)
        raise typer.Exit(code=2) from error
    typer.echo(f"Verified release: {path}")
