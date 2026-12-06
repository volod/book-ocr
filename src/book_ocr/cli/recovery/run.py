"""`book-ocr run`: start, dry-run, or resume a scanned-book recovery run."""

import logging
from pathlib import Path
from typing import TYPE_CHECKING, Any

import typer

from book_ocr.cli import book_app
from book_ocr.cli.context import stage_registry
from book_ocr.support.gpu import GpuRequirementError

if TYPE_CHECKING:
    from book_ocr.contracts.run import BookStageSpec
    from book_ocr.recovery.pipeline.config import Preflight, RunRequest
    from book_ocr.recovery.pipeline.runner import RunOutcome
    from book_ocr.recovery.stages import StageRegistry

_LOG = logging.getLogger(__name__)
_EXIT_REFUSED = 2
# A run that needs the GPU stopped because the GPU became unusable; resume after fixing it.
_EXIT_GPU = 3
_EXIT_VALIDATE = 1


def _validate_vaults(run_dir: Path) -> None:
    """Re-check a vault this run already holds. A run with no vault is unchanged."""
    from book_ocr.recovery.publication.validate import validate_book
    from book_ocr.recovery.publication.vault.constants import (
        RENDER_MANIFEST_FILENAME,
        VAULT_DIRNAME,
    )

    root = run_dir / VAULT_DIRNAME
    if not root.is_dir():
        return
    failed = False
    for vault in sorted(
        path for path in root.iterdir() if path.is_dir() and not path.name.startswith(".")
    ):
        if not (vault / "metadata" / RENDER_MANIFEST_FILENAME).is_file():
            continue
        try:
            report = validate_book(vault, run_dir)
        except (OSError, ValueError) as exc:
            typer.echo(f"[error] {exc}", err=True)
            raise typer.Exit(code=_EXIT_VALIDATE) from exc
        state = "ok" if report.ok else "failed"
        typer.echo(f"[book-ocr] validate {state} -> {vault}")
        failed = failed or not report.ok
        for finding in report.findings:
            typer.echo(f"[book-ocr] {finding.file}: {finding.check}: {finding.detail}", err=True)
    if failed:
        raise typer.Exit(code=_EXIT_VALIDATE)


def _stage_overrides(
    raw: str | None, models: list[str], file_stages: tuple["BookStageSpec", ...] | None
) -> tuple["BookStageSpec", ...] | None:
    """Stage specs from `--stages` (else the config file), with `--stage-model` applied."""
    from book_ocr.contracts.run import BookStageSpec
    from book_ocr.recovery.pipeline.config import stage_specs

    specs = list(
        stage_specs([n.strip() for n in raw.split(",") if n.strip()]) if raw else file_stages or []
    )
    for item in models:
        name, sep, model = item.partition("=")
        if not sep or not model:
            raise ValueError(f"--stage-model {item!r} must be <stage>=<backend>:<name>")
        matches = [i for i, spec in enumerate(specs) if spec.name == name]
        if not matches:
            raise ValueError(f"--stage-model names stage {name!r}, which is not configured")
        specs[matches[0]] = BookStageSpec(name=name, params=specs[matches[0]].params, model=model)
    return tuple(specs) if specs else None


def _request(
    pdf: Path, config: Path | None, cli: dict[str, Any], models: list[str]
) -> "RunRequest":
    from book_ocr.recovery.pipeline.config import RunRequest, load_request_file

    values: dict[str, Any] = load_request_file(config) if config else {}
    stages = _stage_overrides(cli.pop("stages"), models, values.pop("stages", None))
    values.update({key: value for key, value in cli.items() if value is not None})
    if stages:
        values["stages"] = stages
    return RunRequest(source=pdf, **values)


def _report_preflight(plan: "Preflight") -> None:
    if plan.sha256:
        typer.echo(f"[book-ocr] source sha256 {plan.sha256}, {plan.page_count} PDF pages")
    if plan.diagnostics is not None:
        diag = plan.diagnostics
        typer.echo(
            f"[book-ocr] embedded text chars {diag.embedded_text_chars}, "
            f"image-only pages {diag.image_only_pages}/{diag.page_count}"
        )
    if plan.pages:
        typer.echo(
            f"[book-ocr] {len(plan.pages)} page(s) selected in {len(plan.batches)} batch(es)"
        )
    for error in plan.errors:
        typer.echo(f"[error] {error}", err=True)


def _resume(
    run_dir: Path,
    pdf: Path | None,
    dry_run: bool,
    shaping: dict[str, Any],
    registry: "StageRegistry | None",
) -> None:
    from book_ocr.recovery.pipeline.config import read_config, stage_errors
    from book_ocr.recovery.pipeline.runner import resume_run
    from book_ocr.recovery.pipeline.source import verify_source
    from book_ocr.recovery.stages import default_registry

    given = sorted(name for name, value in shaping.items() if value)
    if given:
        raise ValueError(
            f"--resume reads its configuration from {run_dir}/config.json; drop {given}"
        )
    if dry_run:
        config = read_config(run_dir)
        verify_source(run_dir, config.source, pdf)
        errors = stage_errors(config.stages, registry or default_registry(), None)
        for error in errors:
            typer.echo(f"[error] {error}", err=True)
        typer.echo(f"[book-ocr] dry run: resume of {run_dir} {'refused' if errors else 'ok'}")
        if errors:
            raise typer.Exit(code=_EXIT_REFUSED)
        return
    _summarize(resume_run(run_dir, pdf, registry=registry))


def _summarize(outcome: "RunOutcome") -> None:
    counts = ", ".join(f"{key} {value}" for key, value in sorted(outcome.outcomes.items()))
    typer.echo(f"[book-ocr] stage outcomes: {counts or 'nothing to do'}")
    for name, summary in outcome.manifest.summary.items():
        typer.echo(f"[book-ocr]   {name}: " + ", ".join(f"{k} {v}" for k, v in summary.items()))
    typer.echo(f"[book-ocr] run -> {outcome.run_dir}")
    failed = sum(summary.get("failed", 0) for summary in outcome.manifest.summary.values())
    if failed:
        typer.echo(f"[book-ocr] {failed} page stage(s) failed; see `book-ocr status`", err=True)
    _validate_vaults(outcome.run_dir)


@book_app.command("run")
def run_cmd(
    ctx: typer.Context,
    pdf: Path | None = typer.Argument(
        None,
        help="scanned source PDF (optional with --resume, where it must match the recorded one)",
    ),
    pages: str | None = typer.Option(
        None, help="1-based inclusive PDF pages, e.g. 1-20,37,900- (default: all)"
    ),
    batch_pages: int | None = typer.Option(None, help="pages per batch (default 25)"),
    max_attempts: int | None = typer.Option(
        None, help="attempts per page stage before it is recorded failed (default 2)"
    ),
    stages: str | None = typer.Option(
        None, help="comma-separated stage names, in order (default: render)"
    ),
    stage_model: list[str] = typer.Option(
        [], "--stage-model", help="<stage>=<backend>:<name>, repeatable"
    ),
    config: Path | None = typer.Option(
        None, help="YAML/JSON file: pages, batch_pages, max_attempts, source_policy, stages"
    ),
    source_policy: str | None = typer.Option(None, help="copy | symlink (default) | reference"),
    reuse_from: Path | None = typer.Option(
        None, help="earlier run whose stages are taken wherever the cache key matches"
    ),
    resume: Path | None = typer.Option(
        None, help="continue this run directory under its recorded config"
    ),
    out_dir: Path | None = typer.Option(
        None, help="parent of the run directory (default: $DATA_DIR/book-ocr)"
    ),
    dry_run: bool = typer.Option(
        False, "--dry-run", help="validate source, ranges, config, and models; run nothing"
    ),
) -> None:
    """Inventory a scanned PDF, render its pages, and drive the configured stages page by page."""
    from book_ocr.recovery.pipeline.constants import METHOD_DIRNAME
    from book_ocr.recovery.pipeline.runner import BookRunError, check_request, start_run
    from book_ocr.support.paths import resolve_data_dir

    registry = stage_registry(ctx)
    shaping = {
        "pages": pages, "batch_pages": batch_pages, "max_attempts": max_attempts, "stages": stages,
        "stage_model": stage_model, "config": config, "source_policy": source_policy,
        "reuse_from": reuse_from, "out_dir": out_dir,
    }  # fmt: skip
    try:
        if resume is not None:
            _resume(resume, pdf, dry_run, shaping, registry)
            return
        if pdf is None:
            raise ValueError("a source PDF is required unless --resume names a run")
        cli = {
            key: shaping[key]
            for key in (
                "pages",
                "batch_pages",
                "max_attempts",
                "stages",
                "source_policy",
                "reuse_from",
            )
        }
        request = _request(pdf, config, cli, stage_model)
        if dry_run:
            plan = check_request(request, registry=registry)
            _report_preflight(plan)
            typer.echo(f"[book-ocr] dry run {'ok' if plan.ok else 'refused'}; nothing was written")
            if not plan.ok:
                raise typer.Exit(code=_EXIT_REFUSED)
            return
        _summarize(
            start_run(request, out_dir or resolve_data_dir() / METHOD_DIRNAME, registry=registry)
        )
    except BookRunError as exc:
        for error in exc.errors:
            typer.echo(f"[error] {error}", err=True)
        raise typer.Exit(code=_EXIT_REFUSED) from exc
    except GpuRequirementError as exc:
        typer.echo(f"[error] {exc}", err=True)
        raise typer.Exit(code=_EXIT_GPU) from exc
    except ValueError as exc:
        typer.echo(f"[error] {exc}", err=True)
        raise typer.Exit(code=_EXIT_REFUSED) from exc
