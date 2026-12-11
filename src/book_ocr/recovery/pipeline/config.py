"""The run request, its preflight, and the `config.json` a resume reads back.

`preflight` is the whole of `--dry-run`: it opens the source, parses the page ranges, checks every
configured stage (registered, its inputs configured before it, its parameters, its model present)
and the `--reuse-from` run, and returns every problem at once rather than the first. A real run calls
the same function and refuses to start a stage when it reports anything.
"""

import json
from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import yaml
from pydantic import ValidationError

from book_ocr.contracts.run import BookOcrRunConfig, BookSourceRecord, BookStageSpec
from book_ocr.recovery.pipeline.constants import (
    CONFIG_FILENAME,
    CONTRACT_VERSION,
    DEFAULT_BATCH_PAGES,
    DEFAULT_MAX_ATTEMPTS,
    DEFAULT_PAGES,
    DEFAULT_SOURCE_POLICY,
    DEFAULT_STAGES,
    RUN_CONFIG_SCHEMA_ID,
    SOURCE_POLICIES,
)
from book_ocr.recovery.pipeline.inventory import PdfOpenError, inventory_document
from book_ocr.recovery.pipeline.models import OllamaLister, model_problem
from book_ocr.recovery.pipeline.ranges import PageRangeError, batches, parse_page_ranges
from book_ocr.recovery.pipeline.source import sha256_file
from book_ocr.recovery.stages import StageRegistry, resolved_inputs
from book_ocr.support.fsutil import atomic_write_text
from book_ocr.support.pdf import PdfDiagnostics

_FILE_KEYS = (
    "pages",
    "batch_pages",
    "max_attempts",
    "source_policy",
    "stages",
    "recognition_cross_check",
)


@dataclass(frozen=True)
class RunRequest:
    """What the operator asked for, before anything is validated."""

    source: Path
    pages: str = DEFAULT_PAGES
    batch_pages: int = DEFAULT_BATCH_PAGES
    max_attempts: int = DEFAULT_MAX_ATTEMPTS
    source_policy: str = DEFAULT_SOURCE_POLICY
    stages: tuple[BookStageSpec, ...] = tuple(BookStageSpec(name=n) for n in DEFAULT_STAGES)
    reuse_from: Path | None = None
    # Further runs searched after `reuse_from`, in order: a merge reads every input run.
    reuse_also: tuple[Path, ...] = ()
    recognition_cross_check: bool = False


@dataclass(frozen=True)
class Preflight:
    """The validated plan, or the reasons there is none."""

    errors: list[str] = field(default_factory=list)
    sha256: str | None = None
    page_count: int | None = None
    pages: list[int] = field(default_factory=list)
    batches: list[list[int]] = field(default_factory=list)
    diagnostics: PdfDiagnostics | None = None

    @property
    def ok(self) -> bool:
        return not self.errors


def stage_specs(raw: Sequence[Any]) -> tuple[BookStageSpec, ...]:
    """Stage specs from a config file: a bare name or a `{name, params, model}` mapping each."""
    specs = []
    for item in raw:
        if isinstance(item, str):
            specs.append(BookStageSpec(name=item))
        elif isinstance(item, dict):
            specs.append(BookStageSpec.model_validate(item))
        else:
            raise ValueError(f"stage entry {item!r} is neither a name nor a mapping")
    return tuple(specs)


def load_request_file(path: Path) -> dict[str, Any]:
    """The run-shaping keys of a YAML or JSON config file, refusing any key it does not know."""
    payload = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    if not isinstance(payload, dict):
        raise ValueError(f"{path}: a book-ocr config is a mapping")
    unknown = sorted(set(payload) - set(_FILE_KEYS))
    if unknown:
        raise ValueError(f"{path}: unknown keys {unknown}; allowed: {list(_FILE_KEYS)}")
    if "recognition_cross_check" in payload and not isinstance(
        payload["recognition_cross_check"], bool
    ):
        raise ValueError(f"{path}: recognition_cross_check must be a boolean")
    if "stages" in payload:
        payload["stages"] = stage_specs(payload["stages"])
    return payload


def _one_stage_errors(
    spec: BookStageSpec,
    registry: StageRegistry,
    configured_before: Sequence[str],
    ollama_lister: OllamaLister | None,
) -> list[str]:
    """Problems with one registered stage, given the stages configured ahead of it."""
    stage = registry.get(spec.name)
    errors = []
    if spec.name in configured_before:
        errors.append(f"stage {spec.name!r} is configured twice")
    needed = resolved_inputs(stage, configured_before, spec.params)
    missing = [name for name in needed if name not in configured_before]
    if missing:
        errors.append(f"stage {spec.name!r} reads {missing}, which must be configured before it")
    extra = getattr(stage, "validate_configured", None)
    if extra is not None:
        errors.extend(extra(configured_before))
    order = getattr(stage, "validate_order", None)
    if order is not None:
        errors.extend(order(spec.params, configured_before))
    errors.extend(stage.validate_params(spec.params))
    check_model = getattr(stage, "validate_model", None)
    if check_model is not None:
        errors.extend(check_model(spec.model, spec.params))
    if stage.model_required and not spec.model:
        errors.append(f"stage {spec.name!r} needs a model")
    problem = model_problem(spec.model, ollama_lister) if spec.model else None
    if problem:
        errors.append(f"stage {spec.name!r}: {problem}")
    return errors


_USE_HOST = object()


def stage_errors(
    specs: Sequence[BookStageSpec],
    registry: StageRegistry,
    ollama_lister: OllamaLister | None,
    host_vram_mb: int | object | None = _USE_HOST,
) -> list[str]:
    """Every problem with the configured stage list: names, order, parameters, and models."""
    errors: list[str] = []
    seen: list[str] = []
    for spec in specs:
        if spec.name not in registry:
            errors.append(f"unknown stage {spec.name!r}; registered: {registry.names()}")
            continue
        errors.extend(_one_stage_errors(spec, registry, seen, ollama_lister))
        seen.append(spec.name)
    from book_ocr.recovery.stages.gpu import gpu_errors
    from book_ocr.support.gpu import declared_probe

    # A caller that declares the host's VRAM declares its GPU too; otherwise probe the host.
    declared = host_vram_mb if isinstance(host_vram_mb, int) or host_vram_mb is None else None
    probe = None if host_vram_mb is _USE_HOST else (lambda: declared_probe(declared))
    return errors + _vram_errors(specs, host_vram_mb) + gpu_errors(specs, registry, probe)


def _vram_errors(stages: Sequence[BookStageSpec], host_vram_mb: int | object | None) -> list[str]:
    """Refusals for engines whose budget exceeds the host. No budget means no probe."""
    if not any(isinstance(spec.params.get("vram_mb"), dict) for spec in stages):
        return []
    budget = host_vram_mb
    if budget is _USE_HOST:
        from book_ocr.recovery.evaluation.survey.smoke.measure import device_total_mb

        budget = device_total_mb()
    if not isinstance(budget, int) and budget is not None:
        return ["host VRAM must be a number of megabytes or none"]
    from book_ocr.recovery.evaluation.compare.selection.vram import vram_requirement_errors

    return vram_requirement_errors(stages, budget)


def _option_errors(request: RunRequest) -> list[str]:
    errors = []
    if request.source_policy not in SOURCE_POLICIES:
        errors.append(
            f"source policy must be one of {SOURCE_POLICIES}, got {request.source_policy!r}"
        )
    if request.batch_pages < 1:
        errors.append(f"--batch-pages must be at least 1, got {request.batch_pages}")
    if request.max_attempts < 1:
        errors.append(f"--max-attempts must be at least 1, got {request.max_attempts}")
    reused = [request.reuse_from] if request.reuse_from is not None else []
    if request.reuse_also and request.reuse_from is None:
        errors.append("reuse_also needs reuse_from: name the first run to reuse")
    for run in [*reused, *request.reuse_also]:
        if not (run / CONFIG_FILENAME).is_file():
            errors.append(f"--reuse-from {run} is not a book-ocr run (no {CONFIG_FILENAME})")
    return errors


def reuse_runs(config: BookOcrRunConfig) -> list[Path]:
    """Every run a recovery reuses committed stages from, in search order."""
    first = [Path(config.reuse_from)] if config.reuse_from else []
    return [*first, *(Path(run) for run in config.reuse_also)]


def preflight(
    request: RunRequest,
    registry: StageRegistry,
    ollama_lister: OllamaLister | None = None,
    host_vram_mb: int | object | None = _USE_HOST,
) -> Preflight:
    """Validate the source, ranges, options, stages, and models without running a stage."""
    errors = _option_errors(request) + stage_errors(
        request.stages, registry, ollama_lister, host_vram_mb
    )
    if not request.source.is_file():
        return Preflight(errors=[f"source PDF {request.source} does not exist", *errors])
    try:
        document = inventory_document(request.source)
    except PdfOpenError as exc:
        return Preflight(errors=[str(exc), *errors])
    pages: list[int] = []
    try:
        pages = parse_page_ranges(request.pages, document.page_count)
    except PageRangeError as exc:
        errors.append(str(exc))
    plan = batches(pages, request.batch_pages) if pages and request.batch_pages >= 1 else []
    return Preflight(
        errors=errors,
        sha256=sha256_file(request.source),
        page_count=document.page_count,
        pages=pages,
        batches=plan,
        diagnostics=document.diagnostics,
    )


def build_config(
    request: RunRequest, plan: Preflight, source: BookSourceRecord, run_id: str
) -> BookOcrRunConfig:
    return BookOcrRunConfig(
        schema_id=RUN_CONFIG_SCHEMA_ID,
        schema_version=CONTRACT_VERSION,
        kind="book-ocr-run-config",
        run_id=run_id,
        created_at=datetime.now(UTC).isoformat(timespec="seconds"),
        source=source,
        pages_spec=request.pages,
        pages=plan.pages,
        batch_pages=request.batch_pages,
        max_attempts=request.max_attempts,
        stages=list(request.stages),
        reuse_from=str(request.reuse_from.resolve()) if request.reuse_from else None,
        reuse_also=[str(run.resolve()) for run in request.reuse_also],
        recognition_cross_check=request.recognition_cross_check,
    )


def write_config(run_dir: Path, config: BookOcrRunConfig) -> None:
    atomic_write_text(
        run_dir / CONFIG_FILENAME,
        json.dumps(config.model_dump(mode="json"), ensure_ascii=False, indent=2) + "\n",
    )


def read_config(run_dir: Path) -> BookOcrRunConfig:
    """The recorded configuration of `run_dir`, refusing a directory that is not a run."""
    path = run_dir / CONFIG_FILENAME
    if not path.is_file():
        raise ValueError(f"{run_dir} is not a book-ocr run (no {CONFIG_FILENAME})")
    try:
        return BookOcrRunConfig.model_validate_json(path.read_text(encoding="utf-8"))
    except ValidationError as exc:
        raise ValueError(f"{path} is not a readable book-ocr run config: {exc}") from exc
