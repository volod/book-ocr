"""Use the PDF paint trace to distinguish visible text from extraction-only text."""

from collections.abc import Iterator
from dataclasses import dataclass
from itertools import groupby
from typing import Any
from unicodedata import category

import numpy as np
import pymupdf

from book_ocr.recovery.document.assets.boxes import Box, area, pixel_box
from book_ocr.recovery.recognition.engines.protocol import Proposed
from book_ocr.recovery.recognition.hybrid import ORIGINAL, PDF_HIDDEN, PDF_SUSPECT
from book_ocr.recovery.recognition.hybrid.geometry import pdf_box, proposed

_IGNORE_TEXT = 3
_OCCLUDED_FRACTION = 0.95
_CONTRAST = 20
_PAINT_FLAGS = (1 << 3) | (1 << 4)
_FLAGS = (
    pymupdf.TEXTFLAGS_RAWDICT & ~pymupdf.TEXT_PRESERVE_IMAGES
) & ~pymupdf.TEXT_CID_FOR_UNKNOWN_UNICODE


@dataclass(frozen=True)
class NativeLine:
    block: Proposed
    variant: str


def native_lines(page: pymupdf.Page, grey: np.ndarray, scale: float) -> list[NativeLine]:
    """Keep invisible and suspect substrings as evidence, with their own geometry."""
    trace = _char_trace(page)
    lines: list[NativeLine] = []
    for chars in _lines(page):
        for variant, group in groupby(chars, key=lambda item: _status(item, trace)):
            line = _line([char for char, _ in group], variant, page, grey, scale, len(lines))
            if line is not None:
                lines.append(line)
    return lines


def _line(
    segment: list[dict[str, Any]],
    variant: str,
    page: pymupdf.Page,
    grey: np.ndarray,
    scale: float,
    order: int,
) -> NativeLine | None:
    text = "".join(char["c"] for char in segment).strip()
    if not text:
        return None
    rect = pymupdf.Rect(segment[0]["bbox"])
    for char in segment[1:]:
        rect |= pymupdf.Rect(char["bbox"])
    height, width = grey.shape
    box = pdf_box(rect, page, scale, width, height)
    if area(box) == 0:
        return None
    if variant == ORIGINAL and not _has_contrast(grey, box):
        variant = PDF_HIDDEN
    return NativeLine(proposed(box, order, text), variant)


def _lines(page: pymupdf.Page) -> Iterator[list[tuple[dict[str, Any], bool]]]:
    for block in page.get_text("rawdict", flags=_FLAGS)["blocks"]:
        for line in block.get("lines", ()):
            yield [(char, _hidden_span(span)) for span in line["spans"] for char in span["chars"]]


def _hidden_span(span: dict[str, Any]) -> bool:
    return span.get("alpha", 255) == 0 or not (span.get("char_flags", _PAINT_FLAGS) & _PAINT_FLAGS)


def _char_trace(page: pymupdf.Page) -> dict[tuple[float, float, str], str]:
    found: dict[tuple[float, float, str], str] = {}
    occluders = _occluders(page)
    images = [
        (index, pymupdf.Rect(box))
        for index, (kind, box) in enumerate(page.get_bboxlog())
        if kind == "fill-image"
    ]
    for span in page.get_texttrace():
        variant = _paint_status(span, occluders, images)
        for code, _glyph, origin, _box in span["chars"]:
            char = chr(code) if 0 <= code <= 0x10FFFF else "\ufffd"
            key = _key(origin, char)
            if variant == ORIGINAL or key not in found:
                found[key] = variant
    return found


def _occluders(page: pymupdf.Page) -> list[tuple[int, pymupdf.Rect]]:
    # Images can have masks. Only an opaque, plain rectangle proves an occlusion.
    return [
        (path["seqno"], path["rect"])
        for path in page.get_drawings(extended=True)
        if path.get("level") == 0
        and path.get("fill_opacity") == 1.0
        and len(path["items"]) == 1
        and path["items"][0][0] == "re"
    ]


def _paint_status(
    span: dict[str, Any],
    occluders: list[tuple[int, pymupdf.Rect]],
    images: list[tuple[int, pymupdf.Rect]],
) -> str:
    if span["type"] == _IGNORE_TEXT or span["opacity"] <= 0:
        return PDF_HIDDEN
    box = pymupdf.Rect(span["bbox"])
    sequence = int(span["seqno"])
    if _covered(box, sequence, occluders):
        return PDF_HIDDEN
    return PDF_SUSPECT if _covered(box, sequence, images) else ORIGINAL


def _covered(box: pymupdf.Rect, sequence: int, later: list[tuple[int, pymupdf.Rect]]) -> bool:
    size = box.get_area()
    return size > 0 and any(
        seq > sequence and (box & rect).get_area() >= _OCCLUDED_FRACTION * size
        for seq, rect in later
    )


def _key(origin: tuple[float, float], char: str) -> tuple[float, float, str]:
    return round(origin[0], 2), round(origin[1], 2), char


def _status(item: tuple[dict[str, Any], bool], trace: dict[tuple[float, float, str], str]) -> str:
    char, hidden = item
    if hidden:
        return PDF_HIDDEN
    value = str(char["c"])
    if value.isspace():
        return trace.get(_key(char["origin"], value), ORIGINAL)
    status = trace.get(_key(char["origin"], value), PDF_SUSPECT)
    if status != PDF_HIDDEN and any(c == "\ufffd" or category(c) in {"Co", "Cc"} for c in value):
        return PDF_SUSPECT
    return status


def _has_contrast(grey: np.ndarray, box: Box) -> bool:
    height, width = grey.shape
    pixels = pixel_box(box, width, height)
    if pixels is None:
        return False
    x0, y0, x1, y1 = pixels
    patch = grey[y0:y1, x0:x1]
    return int(patch.max()) - int(patch.min()) >= _CONTRAST
