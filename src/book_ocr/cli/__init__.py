"""The `book-ocr` command: recovery, pilot and release review, validation, and export.

`book_app` is the one Typer application. Each command module registers on it at import, so a
consuming project mounts the same commands with ``add_typer(book_app, name=...)``.
"""

from collections.abc import Sequence

import typer

book_app = typer.Typer(
    add_completion=False,
    rich_markup_mode=None,
    no_args_is_help=True,
    help="Scanned-book recovery: a resumable per-page, per-stage run over a scanned PDF.",
)

import book_ocr.cli.align_taxonomy  # noqa: E402
import book_ocr.cli.compare  # noqa: E402
import book_ocr.cli.corpus_graph  # noqa: E402
import book_ocr.cli.engines  # noqa: E402
import book_ocr.cli.info  # noqa: E402
import book_ocr.cli.knowledge_graph  # noqa: E402
import book_ocr.cli.ontology  # noqa: E402
import book_ocr.cli.package  # noqa: E402
import book_ocr.cli.pilot  # noqa: E402
import book_ocr.cli.pilot_review  # noqa: E402
import book_ocr.cli.pilot_run  # noqa: E402
import book_ocr.cli.project  # noqa: E402
import book_ocr.cli.render  # noqa: E402
import book_ocr.cli.review_queue  # noqa: E402
import book_ocr.cli.run  # noqa: E402
import book_ocr.cli.score  # noqa: E402
import book_ocr.cli.status  # noqa: E402
import book_ocr.cli.structure  # noqa: E402
import book_ocr.cli.survey  # noqa: E402
import book_ocr.cli.term_candidates  # noqa: E402
import book_ocr.cli.validate  # noqa: E402
import book_ocr.cli.validate_corpus  # noqa: E402,F401


def main(argv: Sequence[str] | None = None) -> int:
    """Run the `book-ocr` command and return its exit status."""
    from book_ocr.cli.runtime import run_app

    return run_app(book_app, argv, "book-ocr")
