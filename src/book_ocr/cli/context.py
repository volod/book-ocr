"""Invocation-scoped dependencies for mounted commands."""

import typer

from book_ocr.recovery.stages import StageRegistry

_STAGE_REGISTRY_KEY = "book_ocr.stage_registry"


def set_stage_registry(ctx: typer.Context, registry: StageRegistry) -> None:
    """Set the registry for this invocation from a parent or mount callback."""
    ctx.meta[_STAGE_REGISTRY_KEY] = registry


def stage_registry(ctx: typer.Context) -> StageRegistry | None:
    """Read the registry supplied by the caller, if any."""
    value = ctx.meta.get(_STAGE_REGISTRY_KEY)
    return value if isinstance(value, StageRegistry) else None
