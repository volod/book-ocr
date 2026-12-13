"""Layout, OCR, formula, and table stages.

An engine stage's cache key names the engine that actually runs on the page, after `by_page_class`
is resolved. The merge of those readings lives in `blocks.py`.
"""

from collections.abc import Mapping, Sequence
from typing import Any

from book_ocr.recovery.preprocess.constants import (
    ORIGINAL,
    SIGNALS_STAGE,
    VARIANT_NAMES,
    VARIANTS_STAGE,
)
from book_ocr.recovery.recognition.engines.lease import EngineLease
from book_ocr.recovery.recognition.engines.protocol import (
    EngineRead,
    EngineUnavailable,
    write_reading,
)
from book_ocr.recovery.recognition.engines.registry import AdapterRegistry
from book_ocr.recovery.stages import StageContext, StageResult
from book_ocr.recovery.stages.engine_image import (
    UPRIGHT_PARAM,
    UPRIGHT_TURN,
    discard_upright_image,
    on_render,
    page_image,
    write_page_pdf,
)
from book_ocr.recovery.stages.render import RENDER_STAGE
from book_ocr.recovery.stages.routing import (
    batch_page_order,
    engine_inputs,
    routed_params,
    selected_engine,
    selected_variant,
)

LAYOUT_STAGE = "layout"
OCR_STAGE = "ocr"
FORMULA_STAGE = "formula"
TABLE_STAGE = "table"
BLOCKS_STAGE = "blocks"
RECOGNITION_STAGES = (LAYOUT_STAGE, OCR_STAGE, FORMULA_STAGE, TABLE_STAGE)
TOOL_IDENTITY = "book-ocr-engines 1"
BLOCKS_TOOL_IDENTITY = "book-ocr-blocks 1"
_STAGE_VERSION = "1"
_PAGE_PDF = "page.pdf"
_ENGINE_PARAMS = (
    "engine",
    "variant",
    "page_class",
    "by_page_class",
    "variant_by_page_class",
    "vram_mb",
    "ocr_language",
    UPRIGHT_PARAM,
    UPRIGHT_TURN,
)
_DEFAULT_VARIANT = ORIGINAL
_BOX_MAP_RECIPE = "2"


class EngineStage:
    """One recognition stage. The engine is a parameter, so the same stage swaps engines."""

    version = _STAGE_VERSION
    inputs: tuple[str, ...] = (RENDER_STAGE,)
    # The requested turn is already in the effective parameters used for reuse.
    reuse_parameter_inputs: tuple[str, ...] = (SIGNALS_STAGE,)
    reads_source = False
    model_required = False

    def __init__(self, name: str, adapters: AdapterRegistry) -> None:
        self.name = name
        self._adapters = adapters
        self._lease = EngineLease()

    def tool_identity(self) -> str:
        return TOOL_IDENTITY

    def open_batch(self) -> None:
        """Drop the previous batch's server so this batch may start it again."""
        self._lease.reset()

    def close_batch(self) -> None:
        """Stop the server this batch opened. The next stage does not inherit it."""
        self._lease.close()

    def gpu_users(self, spec: Any) -> tuple[str, ...]:
        """The engines this stage may run on the GPU; a run naming any needs a usable GPU."""
        from book_ocr.recovery.stages.gpu import engine_gpu_users

        return engine_gpu_users(spec.params, self._adapters)

    def validate_params(self, params: Mapping[str, Any]) -> list[str]:
        errors = [
            f"{self.name}: unknown parameter {key!r}" for key in params if key not in _ENGINE_PARAMS
        ]
        errors.extend(self._check_engine(params.get("engine"), "engine"))
        errors.extend(_check_variant(self.name, params.get("variant", _DEFAULT_VARIANT)))
        errors.extend(_check_page_class(self.name, params.get("page_class", "")))
        errors.extend(self._check_map(params.get("by_page_class", {})))
        errors.extend(_check_variant_map(self.name, params.get("variant_by_page_class")))
        errors.extend(_check_vram(self.name, params.get("vram_mb")))
        errors.extend(_check_language(self.name, params.get("ocr_language")))
        if not isinstance(params.get(UPRIGHT_PARAM, False), bool):
            errors.append(f"{self.name}: upright must be true or false")
        if UPRIGHT_TURN in params:
            errors.append(f"{self.name}: {UPRIGHT_TURN} is resolved per page, not configured")
        return errors

    def effective_params(
        self, params: Mapping[str, Any], inventory: Any, document: Any, pdf_page: int
    ) -> dict[str, Any]:
        variant = selected_variant(params)
        engine = selected_engine(params)
        resolved: dict[str, Any] = {"engine": engine, "variant": variant}
        if variant != ORIGINAL:
            resolved["box_map_recipe"] = _BOX_MAP_RECIPE
        revision = self._parser_revision(engine)
        if revision is not None:
            resolved["parser_revision"] = revision
        language = params.get("ocr_language")
        if isinstance(language, str) and language:
            resolved["ocr_language"] = language
        turn = int(params.get(UPRIGHT_TURN) or 0)
        if turn and variant == ORIGINAL:
            resolved[UPRIGHT_TURN] = turn
            resolved["box_map_recipe"] = _BOX_MAP_RECIPE
        return resolved

    def _parser_revision(self, engine: str) -> str | None:
        """A changed parser's revision; an unknown engine is refused by validation, not here."""
        try:
            adapter = self._adapters.require(engine)
        except EngineUnavailable:
            return None
        revision = getattr(adapter, "parser_revision", None)
        return revision if isinstance(revision, str) else None

    def page_params(
        self,
        params: Mapping[str, Any],
        inputs: Mapping[str, Any],
        inventory: Any,
        document: Any,
        pdf_page: int,
    ) -> dict[str, Any]:
        """Resolve `page_class` from the classes stage, then the engine that class selects."""
        return self.effective_params(routed_params(params, inputs), inventory, document, pdf_page)

    def inputs_for(
        self, configured_before: Sequence[str], params: Mapping[str, Any] | None = None
    ) -> tuple[str, ...]:
        return engine_inputs(configured_before, params)

    def batch_order(self, run_dir: Any, config: Any, batch: Sequence[int], spec: Any) -> list[int]:
        """Pages of one batch grouped so each routed engine opens once."""
        return batch_page_order(run_dir, config.source.page_count, batch, spec.params)

    def validate_order(
        self, params: Mapping[str, Any], configured_before: Sequence[str]
    ) -> list[str]:
        errors: list[str] = []
        if params.get(UPRIGHT_PARAM) and SIGNALS_STAGE not in configured_before:
            errors.append(f"{self.name}: upright needs the signals stage before it")
        for name in _variant_names(params):
            if name == _DEFAULT_VARIANT:
                continue
            if name not in VARIANT_NAMES:
                errors.append(f"{self.name}: variant {name!r} is not a known variant")
            elif VARIANTS_STAGE not in configured_before:
                errors.append(f"{self.name}: variant {name!r} needs the variants stage before it")
        return errors

    def run(self, ctx: StageContext) -> StageResult:
        adapter = self._adapter(ctx)
        if getattr(adapter, "shares_reading", False):
            shared = _shared(ctx, adapter.engine_id, self.name)
            if shared is not None:
                reading, source = shared
                write_reading(ctx.work_dir, reading)
                return StageResult(meta={**_meta(reading), "shared_from": source})
        self._lease.use(adapter)
        pdf = ctx.work_dir / _PAGE_PDF
        try:
            image = page_image(ctx, _variant(ctx.params), pdf, _language(ctx))
            write_page_pdf(ctx, image)
            reading = on_render(adapter.read(image.request, self.name), image)
        finally:
            pdf.unlink(missing_ok=True)
            discard_upright_image(ctx.work_dir)
        write_reading(ctx.work_dir, reading)
        turn = ctx.params.get(UPRIGHT_TURN)
        return StageResult(meta={**_meta(reading), **({UPRIGHT_TURN: turn} if turn else {})})

    def _adapter(self, ctx: StageContext) -> Any:
        engine_id = str(ctx.params["engine"])
        adapter = self._adapters.require(engine_id)
        if self.name not in adapter.stages:
            raise EngineUnavailable(engine_id, f"does not serve stage {self.name}")
        return adapter

    def _check_engine(self, engine: object, where: str) -> list[str]:
        if not isinstance(engine, str) or not engine:
            return [f"{self.name}: {where} must name an engine"]
        try:
            adapter = self._adapters.require(engine)
        except EngineUnavailable as exc:
            return [_named(exc)]
        if self.name not in adapter.stages:
            return [f"{self.name}: engine {engine} does not serve this stage"]
        try:
            adapter.available()
        except EngineUnavailable as exc:
            return [_named(exc)]
        return []

    def _check_map(self, raw: object) -> list[str]:
        if not isinstance(raw, dict):
            return [f"{self.name}: by_page_class must be a mapping of page class to engine"]
        errors: list[str] = []
        for key, engine in raw.items():
            if not isinstance(key, str):
                errors.append(f"{self.name}: by_page_class keys must be strings")
                continue
            errors.extend(self._check_engine(engine, f"by_page_class[{key}]"))
        return errors


def recognition_stages(adapters: AdapterRegistry) -> tuple[Any, ...]:
    """The five stages a recovery run adds to render: four engines and the ledger merge."""
    from book_ocr.recovery.stages.blocks import BlocksStage

    engines = tuple(EngineStage(name, adapters) for name in RECOGNITION_STAGES)
    return (*engines, BlocksStage())


def _variant(params: Mapping[str, Any]) -> str:
    return str(params.get("variant") or _DEFAULT_VARIANT)


def _variant_names(params: Mapping[str, Any]) -> list[str]:
    names = [_variant(params)]
    raw = params.get("variant_by_page_class") or {}
    if isinstance(raw, dict):
        names.extend(str(value) for value in raw.values())
    return names


def _language(ctx: StageContext) -> str | None:
    language = ctx.params.get("ocr_language")
    if isinstance(language, str) and language:
        return language
    return None


def _shared(ctx: StageContext, engine: str, stage: str) -> tuple[EngineRead, str] | None:
    from book_ocr.recovery.stages.shared_reading import shared_reading

    return shared_reading(ctx, engine, _variant(ctx.params), stage, TOOL_IDENTITY)


def _meta(reading: EngineRead) -> dict[str, Any]:
    return {
        "engine": reading.engine,
        "model": reading.model,
        "variant": reading.variant,
        "blocks": len(reading.blocks),
    }


def _check_variant(stage: str, variant: object) -> list[str]:
    if isinstance(variant, str) and variant:
        return []
    return [f"{stage}: variant must be a non-empty string"]


def _check_page_class(stage: str, page_class: object) -> list[str]:
    if isinstance(page_class, str):
        return []
    return [f"{stage}: page_class must be a string"]


def _named(exc: EngineUnavailable) -> str:
    return f"{type(exc).__name__}: {exc}"


def _check_variant_map(stage: str, raw: object) -> list[str]:
    if raw is None:
        return []
    if not isinstance(raw, dict):
        return [f"{stage}: variant_by_page_class must be a mapping of page class to variant"]
    errors: list[str] = []
    for key, variant in raw.items():
        if not isinstance(key, str):
            errors.append(f"{stage}: variant_by_page_class keys must be strings")
            continue
        errors.extend(_check_variant(stage, variant))
    return errors


def _check_vram(stage: str, raw: object) -> list[str]:
    if raw is None:
        return []
    if not isinstance(raw, dict):
        return [f"{stage}: vram_mb must be a mapping of engine to megabytes"]
    errors: list[str] = []
    for engine, need in raw.items():
        if not isinstance(engine, str) or not engine:
            errors.append(f"{stage}: vram_mb keys must name an engine")
            continue
        if isinstance(need, bool) or not isinstance(need, (int, float)):
            errors.append(f"{stage}: vram_mb[{engine}] must be a number of megabytes")
        elif need < 0:
            errors.append(f"{stage}: vram_mb[{engine}] must not be negative")
    return errors


def _check_language(stage: str, raw: object) -> list[str]:
    if raw is None:
        return []
    if isinstance(raw, str) and raw:
        return []
    return [f"{stage}: ocr_language must be a non-empty string"]
