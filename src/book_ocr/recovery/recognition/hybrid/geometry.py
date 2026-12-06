"""Map PDF placements to the same pixels used for recognition and publication."""

import pymupdf

from book_ocr.recovery.document.assets.boxes import Box, area, clip, pixel_box
from book_ocr.recovery.recognition.engines.protocol import Proposed


def pdf_box(rect: pymupdf.Rect, page: pymupdf.Page, scale: float, width: int, height: int) -> Box:
    rotated = rect * page.rotation_matrix
    return clip(Box(*(value * scale for value in rotated)), width, height)


def bounds(proposal: Proposed) -> Box:
    return Box(proposal.x0, proposal.y0, proposal.x1, proposal.y1)


def proposed(
    box: Box, order: int, text: str = "", kind: str = "body", confidence: float | None = None
) -> Proposed:
    return Proposed(kind, order, box.x0, box.y0, box.x1, box.y1, text, confidence)


def shared(left: Box, right: Box) -> float:
    return max(0.0, min(left.x1, right.x1) - max(left.x0, right.x0)) * max(
        0.0, min(left.y1, right.y1) - max(left.y0, right.y0)
    )


def cover(inner: Box, outer: Box) -> float:
    size = area(inner)
    return shared(inner, outer) / size if size else 0.0


def asset_name(box: Box, width: int, height: int) -> str | None:
    pixels = pixel_box(box, width, height)
    if pixels is None:
        return None
    return "image-" + "-".join(str(value) for value in pixels) + ".png"
