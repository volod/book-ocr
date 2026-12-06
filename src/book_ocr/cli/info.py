"""`book-ocr info`: the installed distribution, import package, and version."""

import typer

from book_ocr.cli import book_app
from book_ocr.support.metadata import project_info


@book_app.command("info")
def info_cmd() -> None:
    """Show the installed project identity."""
    info = project_info()
    typer.echo(f"{info.distribution} {info.version} ({info.package})")
