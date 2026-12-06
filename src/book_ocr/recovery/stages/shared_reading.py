"""Reuse a whole-page reading that an earlier recognition stage already stored.

A candidate engine ignores the stage name: one command returns layout, lines, formulas, and
tables together. Copying that reading keeps the model unloaded for the later stages.

The copy sits outside the copying stage's cache key, so it is taken only when the sibling's
committed record names the same request: the same tool, model, and effective parameters
(engine, variant, language, box-map recipe), the same input digests, and intact outputs. A
sibling read in another language, by another model, or from an earlier render is read again.
"""

from collections.abc import Mapping
from pathlib import Path

from book_ocr.contracts.run import BookStageRecord
from book_ocr.recovery.pipeline.cache import (
    digest_json,
    outputs_digest,
    outputs_intact,
    read_record,
    stage_dir,
)
from book_ocr.recovery.pipeline.constants import READING_FILENAME, STATUS_DONE
from book_ocr.recovery.recognition.engines.protocol import EngineRead, read_reading
from book_ocr.recovery.stages import StageContext
from book_ocr.recovery.stages.recognize import RECOGNITION_STAGES


def shared_reading(
    ctx: StageContext, engine: str, variant: str, stage: str, tool: str
) -> tuple[EngineRead, str] | None:
    """A sibling stage's blocks, relabeled for `stage`, and that stage's name."""
    source = _source(ctx, engine, variant, stage, tool)
    if source is None:
        return None
    found, reading = source
    copied = EngineRead(reading.engine, reading.model, reading.variant, stage, reading.blocks)
    return copied, found


def _source(
    ctx: StageContext, engine: str, variant: str, stage: str, tool: str
) -> tuple[str, EngineRead] | None:
    for name in RECOGNITION_STAGES:
        if name == stage:
            continue
        directory = stage_dir(ctx.run_dir, ctx.page_id, name)
        record = read_record(directory)
        if record is None or not _same_request(record, directory, ctx, tool):
            continue
        try:
            reading = read_reading(directory / READING_FILENAME)
        except (OSError, ValueError):
            continue
        if reading.engine != engine or reading.variant != variant or not reading.blocks:
            continue
        return name, reading
    return None


def _same_request(record: BookStageRecord, directory: Path, ctx: StageContext, tool: str) -> bool:
    """True when the sibling ran this stage's exact request and its files are unchanged."""
    return (
        record.status == STATUS_DONE
        and record.tool == tool
        and record.model == ctx.model
        and record.params_digest == digest_json(dict(ctx.params))
        and _same_inputs(record, ctx.inputs)
        and outputs_intact(directory, record)
    )


def _same_inputs(record: BookStageRecord, inputs: Mapping[str, Path]) -> bool:
    for name, directory in inputs.items():
        upstream = read_record(directory)
        if upstream is None or record.input_digests.get(name) != outputs_digest(upstream):
            return False
    return True
