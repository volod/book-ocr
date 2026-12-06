"""The committed hybrid-stage evidence streams."""

from pathlib import Path

from book_ocr.recovery.pipeline.constants import READING_FILENAME
from book_ocr.recovery.recognition.engines.protocol import EngineRead, read_reading, write_reading
from book_ocr.recovery.recognition.hybrid import (
    HYBRID_STAGE,
    OCR_ENGINE,
    ORIGINAL,
    PDF_HIDDEN,
    PDF_NATIVE,
    PDF_SUSPECT,
    PDF_VISUAL,
)

_STREAMS = (
    ("native", PDF_NATIVE, ORIGINAL),
    ("hidden", PDF_NATIVE, PDF_HIDDEN),
    ("suspect", PDF_NATIVE, PDF_SUSPECT),
    ("ocr", OCR_ENGINE, ORIGINAL),
    ("visuals", PDF_VISUAL, ORIGINAL),
)


def write_streams(work: Path, reads: dict[str, EngineRead]) -> None:
    for name, engine, variant in _STREAMS:
        directory = work / name
        directory.mkdir()
        reading = reads.get(name, EngineRead(engine, None, variant, HYBRID_STAGE, ()))
        write_reading(directory, reading)


def read_streams(directory: Path) -> list[EngineRead]:
    return [read_reading(directory / name / READING_FILENAME) for name, _, _ in _STREAMS]
