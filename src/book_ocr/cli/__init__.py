"""The `book-ocr` command: recovery, pilot and release review, validation, and export.

`book_app` is the one Typer application. Commands are grouped by domain -- `recovery`,
`evaluation`, `publication`, and `knowledge` -- and each group package imports its command
modules, which register on `book_app` at import. A consuming project mounts the same commands with
``add_typer(book_app, name=...)``.
"""

from collections.abc import Sequence

import typer

book_app = typer.Typer(
    add_completion=False,
    rich_markup_mode=None,
    no_args_is_help=True,
    help="Scanned-book recovery: a resumable per-page, per-stage run over a scanned PDF.",
)

# Import order is registration order, and `--help` lists commands in it: the workflow order.
# isort: off
from book_ocr.cli import recovery, evaluation, publication, knowledge, info  # noqa: E402,F401
# isort: on


def main(argv: Sequence[str] | None = None) -> int:
    """Run the `book-ocr` command and return its exit status."""
    from book_ocr.cli.runtime import run_app

    return run_app(book_app, argv, "book-ocr")
