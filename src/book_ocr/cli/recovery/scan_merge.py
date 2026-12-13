"""`book-ocr scan-merge`: one recovered result from the best page of each scan."""

from pathlib import Path

import typer

from book_ocr.cli import book_app
from book_ocr.cli.context import stage_registry
from book_ocr.support.gpu import GpuRequirementError

_EXIT_REFUSED = 2
_EXIT_GPU = 3


@book_app.command("scan-merge")
def scan_merge_cmd(
    ctx: typer.Context,
    results: list[Path] = typer.Option(
        [], "--in", help="a result to merge; give two or more, the first sets the stage profile"
    ),
    out_dir: Path = typer.Option(..., "--out", help="the merge output directory"),
    labels: list[str] = typer.Option([], "--label", help="a name per input, in order"),
    dry_run: bool = typer.Option(
        False, "--dry-run", help="write the comparison, plan, and merged PDF; recognize nothing"
    ),
    override_edition: str = typer.Option(
        "",
        "--override-edition",
        help="why inputs whose identity records are another edition or conflict are merged "
        "anyway; recorded in the merge plan",
    ),
) -> None:
    """Compose a merged PDF from each page's best scan and recover it, reusing readings.

    Rerun with the same --out to resume a stopped merge.
    """
    from book_ocr.recovery.multiscan.merge import merge_results
    from book_ocr.recovery.multiscan.plan import plan_path
    from book_ocr.recovery.pipeline.runner import BookRunError

    if len(results) < 2 and not plan_path(out_dir).is_file():
        typer.echo("[error] give at least two --in results", err=True)
        raise typer.Exit(code=_EXIT_REFUSED)
    try:
        outcome = merge_results(
            results,
            out_dir,
            labels=labels,
            dry_run=dry_run,
            registry=stage_registry(ctx),
            override_reason=override_edition,
        )
    except BookRunError as exc:
        for error in exc.errors:
            typer.echo(f"[error] {error}", err=True)
        raise typer.Exit(code=_EXIT_REFUSED) from exc
    except GpuRequirementError as exc:
        typer.echo(f"[error] {exc}", err=True)
        raise typer.Exit(code=_EXIT_GPU) from exc
    except (OSError, ValueError) as exc:
        typer.echo(f"[error] {exc}", err=True)
        raise typer.Exit(code=_EXIT_REFUSED) from exc
    plan = outcome.plan
    for item in plan.inputs:
        typer.echo(f"[book-ocr] input {item.label}: {item.citation}")
    if plan.override_reason:
        typer.echo(f"[book-ocr] merged across editions because: {plan.override_reason}")
    sources: dict[str, int] = {}
    for page in plan.pages:
        label = plan.inputs[page.scan].label
        sources[label] = sources.get(label, 0) + 1
    summary = ", ".join(f"{label} {count}" for label, count in sources.items())
    typer.echo(f"[book-ocr] merged {len(plan.pages)} pages: {summary}")
    if plan.missing_everywhere:
        typer.echo(f"[book-ocr] printed pages no scan holds: {', '.join(plan.missing_everywhere)}")
    typer.echo(f"[book-ocr] plan -> {outcome.plan_path}")
    if outcome.run_dir is None:
        typer.echo("[book-ocr] dry run: nothing recognized")
        return
    typer.echo(
        f"[book-ocr] recognition reused {plan.reused_stages}, recomputed {plan.recomputed_stages}"
    )
    typer.echo(f"[book-ocr] merged run -> {outcome.run_dir}")
