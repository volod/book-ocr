"""Find OCR windows and non-text ink in the rendered frame."""

from collections.abc import Iterable

import cv2
import numpy as np

from book_ocr.recovery.document.assets.boxes import Box, pixel_box
from book_ocr.recovery.recognition.engines.protocol import Proposed
from book_ocr.recovery.recognition.hybrid.geometry import bounds

_CONTRAST = 18
_PAD_MIN = 12
_TEXT_PAD = 2
_MIN_INK = 24


def ink(grey: np.ndarray) -> np.ndarray:
    """Keep local contrast on paper, including light lettering on a dark panel."""
    return np.asarray(cv2.absdiff(grey, background(grey)) > _CONTRAST)


def background(grey: np.ndarray) -> np.ndarray:
    short = min(grey.shape)
    window = min(61, max(3, short // 22)) | 1
    return np.asarray(cv2.medianBlur(grey, window), dtype=np.uint8)


def flatten(grey: np.ndarray) -> np.ndarray:
    base = np.maximum(background(grey), 1)
    return np.asarray(cv2.divide(grey, base, scale=255), dtype=np.uint8)


def clear(mask: np.ndarray, boxes: Iterable[Box], pad: int = _TEXT_PAD) -> None:
    for box in boxes:
        _clear_box(mask, box, pad)


def _clear_box(mask: np.ndarray, box: Box, pad: int) -> None:
    height, width = mask.shape
    pixel = pixel_box(Box(box.x0 - pad, box.y0 - pad, box.x1 + pad, box.y1 + pad), width, height)
    if pixel is not None:
        x0, y0, x1, y1 = pixel
        mask[y0:y1, x0:x1] = 0


def window_of(mask: np.ndarray) -> tuple[int, int, int, int] | None:
    height, width = mask.shape
    ys, xs = np.nonzero(mask)
    if len(xs) < _MIN_INK:
        return None
    pad = max(_PAD_MIN, min(height, width) // 48)
    box = Box(
        float(xs.min()) - pad,
        float(ys.min()) - pad,
        float(xs.max()) + pad + 1,
        float(ys.max()) + pad + 1,
    )
    return pixel_box(box, width, height)


def ocr_input(
    grey: np.ndarray, mask: np.ndarray, trusted: Iterable[Proposed]
) -> tuple[np.ndarray, tuple[int, int, int, int] | None]:
    residual = mask.copy()
    image = grey.copy()
    boxes = [bounds(line) for line in trusted]
    clear(residual, boxes)
    height, width = grey.shape
    for box in boxes:
        pixels = pixel_box(box, width, height)
        if pixels is not None:
            x0, y0, x1, y1 = pixels
            image[y0:y1, x0:x1] = 255
    return image, window_of(residual)
