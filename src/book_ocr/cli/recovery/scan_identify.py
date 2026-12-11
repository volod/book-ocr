"""`book-ocr scan-identify`: the operator's interactive decision on every bibliographic field."""

from pathlib import Path

import typer

from book_ocr.cli import book_app
from book_ocr.cli.recovery.asking import current_user, terminal_ask

_EXIT_NOT_RECORDED = 1
_EXIT_REFUSED = 2


@book_app.command("scan-identify")
def scan_identify_cmd(
    result: Path = typer.Argument(..., help="a quick-start work dir, merge output, or run dir"),
    reviewer: str | None = typer.Option(None, "--reviewer", help="your name for the record"),
    proposal: Path | None = typer.Option(
        None, "--proposal", help="an agent proposal (default: identity/agent-proposal.json)"
    ),
    language: str | None = typer.Option(
        None, "--language", help="the book's language tag (default: detected from the text)"
    ),
) -> None:
    """Show each field with its evidence and keep, accept, correct, or clear it.

    It also writes identity/prompt.md, which Claude Code or another model that reads page images
    can follow. Run it again to see that model's values. Decisions go to identity/declared.json.
    """
    from book_ocr.recovery.identity.assist.session import (
        IdentifySessionOptions,
        run_identify_session,
    )
    from book_ocr.recovery.identity.identify import IdentifyOptions
    from book_ocr.recovery.multiscan.results import resolve_run

    try:
        run_dir = resolve_run(result)
        options = IdentifySessionOptions(
            reviewer=reviewer or current_user(),
            proposal=proposal,
            identify=IdentifyOptions(language=language),
        )
        identity = run_identify_session(run_dir, terminal_ask, typer.echo, options)
    except (OSError, ValueError) as exc:
        typer.echo(f"[error] {exc}", err=True)
        raise typer.Exit(code=_EXIT_REFUSED) from exc
    if identity is None:
        typer.echo("[book-ocr] no decision recorded")
        raise typer.Exit(code=_EXIT_NOT_RECORDED)
    typer.echo(f"[book-ocr] citation: {identity.citation}")
