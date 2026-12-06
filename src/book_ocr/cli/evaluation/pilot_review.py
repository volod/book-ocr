"""Prepare, review, and publish a frozen pilot reference."""

import json
from dataclasses import asdict
from pathlib import Path

import typer

from book_ocr.cli import book_app

review_app = typer.Typer(no_args_is_help=True, help="Human transcription of a frozen book pilot.")
book_app.add_typer(review_app, name="pilot-review")


@review_app.command("prepare")
def prepare_cmd(
    source: Path = typer.Option(..., "--source", help="original scanned PDF"),
    pilot: Path = typer.Option(..., "--pilot", help="frozen pilot_pages.json"),
    primary: Path = typer.Option(..., "--primary", help="layout-rich recognition run"),
    alternate: Path = typer.Option(..., "--alternate", help="second recognition engine run"),
    alternate_override: Path | None = typer.Option(
        None, "--alternate-override", help="same second engine with a better variant on a subset"
    ),
    output: Path | None = typer.Option(None, "--output", help="review bundle directory"),
    primary_engine: str | None = typer.Option(
        None, "--primary-engine", help="engine to read when the primary ledger holds several"
    ),
    alternate_engine: str | None = typer.Option(
        None, "--alternate-engine", help="engine to read when the alternate ledger holds several"
    ),
) -> None:
    """Create a blind review bundle with a scan and an immutable pre-draft for each page."""
    from book_ocr.recovery.evaluation.pilot.prepare import DraftInput, prepare

    target = output if output is not None else primary / "pilot" / "reference-review"
    inputs = DraftInput(
        source, pilot, primary, alternate, alternate_override, primary_engine, alternate_engine
    )
    try:
        prepare(inputs, target)
    except (OSError, ValueError) as exc:
        typer.echo(f"[error] {exc}", err=True)
        raise typer.Exit(code=2) from exc
    typer.echo(f"[book-ocr] pilot review -> {target}")


@review_app.command("open")
def open_cmd(
    bundle: Path = typer.Argument(..., help="pilot review bundle"),
    port: int = typer.Option(
        8765, "--port", min=0, max=65535, help="local port (0 picks a free port)"
    ),
) -> None:
    """Open the local worksheet server for a human reviewer."""
    from book_ocr.recovery.evaluation.pilot.session import Review
    from book_ocr.recovery.evaluation.pilot.worksheet.server import serve

    try:
        serve(Review(bundle), port)
    except KeyboardInterrupt:
        return
    except (OSError, ValueError) as exc:
        typer.echo(f"[error] {exc}", err=True)
        raise typer.Exit(code=2) from exc


@review_app.command("status")
def status_cmd(bundle: Path = typer.Argument(..., help="pilot review bundle")) -> None:
    """Show latest saved decisions without opening the worksheet."""
    from book_ocr.recovery.evaluation.pilot.session import Review

    try:
        rows = Review(bundle).status()
    except (OSError, ValueError) as exc:
        typer.echo(f"[error] {exc}", err=True)
        raise typer.Exit(code=2) from exc
    for row in rows:
        label = "accepted" if row["accepted"] else "pending"
        check = (
            f", agent check {row['agent_check']} with {row['unchecked']} field(s) unchecked"
            if row["agent_check"] is not None
            else ""
        )
        typer.echo(f"{row['id']} {row['page_class']}: {label} (revision {row['version']}{check})")
    count = sum(row["accepted"] for row in rows)
    checked = sum(row["agent_check"] is not None and row["unchecked"] == 0 for row in rows)
    typer.echo(f"[book-ocr] {count}/{len(rows)} pilot pages accepted")
    typer.echo(f"[book-ocr] {checked}/{len(rows)} pilot pages fully agent-checked")


@review_app.command("agent-check")
def agent_check_cmd(
    bundle: Path = typer.Argument(..., help="pilot review bundle"),
    check: Path = typer.Argument(..., help="book-ocr.pilot-agent-check JSON for one page"),
) -> None:
    """Append the agent's check of one page; the pre-draft and the reviewer's revisions stay."""
    from book_ocr.contracts.pilot_review import PilotAgentCheck
    from book_ocr.recovery.evaluation.pilot.session import Review

    try:
        record = PilotAgentCheck.model_validate_json(check.read_bytes())
        number = Review(bundle).record_check(record)
    except (OSError, KeyError, ValueError) as exc:
        typer.echo(f"[error] {exc}", err=True)
        raise typer.Exit(code=2) from exc
    typer.echo(f"[book-ocr] agent check {number} of {record.page_id} recorded")


@review_app.command("verify-agent-checks")
def verify_agent_checks_cmd(
    bundle: Path = typer.Argument(..., help="pilot review bundle"),
    pilot: Path | None = typer.Option(None, "--pilot", help="exact frozen pilot_pages.json"),
    allow_incomplete: bool = typer.Option(
        False, "--allow-incomplete", help="report in-progress checks without a coverage failure"
    ),
) -> None:
    """Verify scans, pre-drafts, and agent revisions and print metadata-only JSON counts."""
    from book_ocr.recovery.evaluation.pilot.session import Review

    try:
        report = Review(bundle).verify_agent_checks(pilot)
    except (OSError, ValueError) as exc:
        typer.echo(f"[error] {exc}", err=True)
        raise typer.Exit(code=2) from exc
    typer.echo(json.dumps(asdict(report), indent=2))
    if report.incomplete and not allow_incomplete:
        typer.echo("[error] agent checks are incomplete", err=True)
        raise typer.Exit(code=2)


@review_app.command("sample-confirmed")
def sample_confirmed_cmd(
    bundle: Path = typer.Argument(..., help="pilot review bundle"),
    size: int = typer.Option(30, "--size", min=1, help="confirmed field verdicts to draw"),
    seed: int = typer.Option(0, "--seed", help="sample seed"),
) -> None:
    """Print a seeded sample of the agent's confirmed fields as JSON for an independent check."""
    from book_ocr.recovery.evaluation.pilot.agent.confirmed_sample import confirmed_sample
    from book_ocr.recovery.evaluation.pilot.session import Review

    try:
        rows = confirmed_sample(Review(bundle), size, seed)
    except (OSError, ValueError) as exc:
        typer.echo(f"[error] {exc}", err=True)
        raise typer.Exit(code=2) from exc
    typer.echo(json.dumps([asdict(row) for row in rows], indent=2, ensure_ascii=False))


@review_app.command("finalize")
def finalize_cmd(bundle: Path = typer.Argument(..., help="pilot review bundle")) -> None:
    """Write the scoreable reference and its checksum and reviewer record."""
    from book_ocr.recovery.evaluation.pilot.session import Review

    try:
        target = Review(bundle).finalize()
    except (OSError, ValueError) as exc:
        typer.echo(f"[error] {exc}", err=True)
        raise typer.Exit(code=2) from exc
    typer.echo(f"[book-ocr] reference -> {target}")
