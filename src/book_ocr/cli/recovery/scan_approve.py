"""`book-ocr scan-approve`: an assisted, recorded approval of one recovered result."""

import getpass
from collections.abc import Sequence
from pathlib import Path

import typer

from book_ocr.cli import book_app

_EXIT_NOT_APPROVED = 1
_EXIT_REFUSED = 2


@book_app.command("scan-approve")
def scan_approve_cmd(
    result: Path = typer.Argument(..., help="a quick-start work dir, merge output, or run dir"),
    status: bool = typer.Option(
        False, "--status", help="only report whether a current approval holds (exit 1 if not)"
    ),
    sample_size: int = typer.Option(8, "--sample", min=1, help="pages to verify"),
    seed: int | None = typer.Option(None, "--seed", help="sample seed (default: from the run id)"),
    reviewer: str | None = typer.Option(None, "--reviewer", help="your name for the record"),
    agent_verdicts: Path | None = typer.Option(
        None,
        "--agent-verdicts",
        help="an agent verdict file (default: approval/agent-verdicts.json)",
    ),
) -> None:
    """Walk through computed checks and a page sample, then record a verdict.

    It also writes approval/prompt.md, which Claude Code or another model that reads images can
    follow to check the same sample. Run it again to fold that model's verdicts in.
    """
    from book_ocr.recovery.multiscan.approval.session import SessionOptions, run_session
    from book_ocr.recovery.multiscan.approval.summary import approval_status
    from book_ocr.recovery.multiscan.results import resolve_run

    try:
        run_dir = resolve_run(result)
        if status:
            holds, sentence = approval_status(run_dir)
            typer.echo(f"[book-ocr] approval: {sentence}")
            if not holds:
                raise typer.Exit(code=_EXIT_NOT_APPROVED)
            return
        options = SessionOptions(
            reviewer=reviewer or _user(),
            sample_size=sample_size,
            seed=seed,
            agent_verdicts=agent_verdicts,
        )
        approval = run_session(run_dir, _ask, typer.echo, options)
    except (OSError, ValueError) as exc:
        typer.echo(f"[error] {exc}", err=True)
        raise typer.Exit(code=_EXIT_REFUSED) from exc
    if approval is None:
        typer.echo("[book-ocr] no verdict recorded: waiting for the second opinion")
        raise typer.Exit(code=_EXIT_NOT_APPROVED)
    if approval.verdict != "approved":
        raise typer.Exit(code=_EXIT_NOT_APPROVED)


def _ask(question: str, choices: Sequence[str] = (), default: str = "") -> str:
    """Prompt until the answer is one of `choices` (any answer when there are none)."""
    shown = f"{question} [{'/'.join(choices)}]" if choices else question
    while True:
        answer = str(typer.prompt(shown, default=default, show_default=bool(default))).strip()
        if not choices or answer in choices:
            return answer
        typer.echo(f"Answer one of: {', '.join(choices)}")


def _user() -> str:
    try:
        return getpass.getuser()
    except (KeyError, OSError):
        return "operator"
