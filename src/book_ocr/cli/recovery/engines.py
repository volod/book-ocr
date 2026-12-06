"""`book-ocr engines`: which ledger engines can run on this host."""

import typer

from book_ocr.cli import book_app


@book_app.command("engines")
def engines_cmd() -> None:
    """List each ledger engine, the stages it serves, and whether it can run here."""
    from book_ocr.recovery.recognition.engines.registry import describe_engines

    for line in describe_engines():
        typer.echo(line)
