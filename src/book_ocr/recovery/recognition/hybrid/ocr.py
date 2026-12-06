"""Run the local Tesseract CLI on rendered pixels and keep both lines and words."""

import csv
import io
import os
import re
import shutil
import subprocess
from collections.abc import Iterable
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import numpy as np

from book_ocr.recovery.document.assets.boxes import Box, unite
from book_ocr.recovery.preprocess.images import encode_png
from book_ocr.recovery.preprocess.variants.geometry import Affine, apply_affine, rotate_upright
from book_ocr.recovery.recognition.engines.protocol import Proposed
from book_ocr.recovery.recognition.hybrid.geometry import bounds, proposed
from book_ocr.support.fsutil import sha256_file

DEFAULT_LANGUAGE = "eng"
LANGUAGE = re.compile(r"[A-Za-z0-9_]+(?:\+[A-Za-z0-9_]+)*")
_TIMEOUT = 120
_THREADS = "1"
_POINTS_PER_INCH = 72


@dataclass(frozen=True)
class OcrPage:
    groups: tuple[tuple[Proposed, ...], ...] = ()
    words: tuple[Proposed, ...] = ()
    error: str | None = None

    @property
    def lines(self) -> tuple[Proposed, ...]:
        return tuple(join_words(group, i) for i, group in enumerate(self.groups))


@lru_cache(maxsize=8)
def engine_identity(language: str) -> str:
    executable = shutil.which("tesseract")
    if executable is None:
        return "unavailable"
    try:
        version = _call([executable, "--version"]).stdout.decode().splitlines()[0]
        langs = _call([executable, "--list-langs"]).stdout.decode().splitlines()[0]
    except (OSError, subprocess.SubprocessError, IndexError):
        return "unavailable"
    directory = re.search(r'"([^"]+)"', langs)
    if not directory:
        return version
    identities = [
        f"{name}:{sha256_file(path) if path.is_file() else 'missing'}"
        for name in language.split("+")
        for path in [Path(directory[1]) / f"{name}.traineddata"]
    ]
    return f"{version} ({', '.join(identities)})"


def recognize(
    grey: np.ndarray, window: tuple[int, int, int, int], language: str, rotation: int, scale: float
) -> OcrPage:
    """Map OCR boxes back through the crop translation and fallback rotation."""
    left, top, right, bottom = window
    crop = grey[top:bottom, left:right]
    dpi = round(scale * _POINTS_PER_INCH)
    try:
        read = _recognize(crop, language, dpi, 0, left, top)
        if not read.words and rotation:
            return _recognize(crop, language, dpi, rotation, left, top)
        return read
    except subprocess.CalledProcessError as exc:
        message = exc.stderr.decode("ascii", errors="replace").splitlines()
        return OcrPage(error=message[0] if message else f"Tesseract exited {exc.returncode}")
    except (OSError, subprocess.TimeoutExpired) as exc:
        return OcrPage(error=str(exc).encode("ascii", errors="backslashreplace").decode("ascii"))


def _recognize(
    crop: np.ndarray, language: str, dpi: int, rotation: int, left: int, top: int
) -> OcrPage:
    pixels, transform = rotate_upright(crop, rotation)
    # TSV describes exclusive pixel bounds. The affine maps pixel centers.
    input_png = encode_png(pixels)
    for mode in ("3", "11"):
        result = _call(
            [
                "tesseract",
                "stdin",
                "stdout",
                "--dpi",
                str(dpi),
                "-l",
                language,
                "--psm",
                mode,
                "tsv",
            ],
            input_png,
        )
        reading = _parse(result.stdout.decode("utf-8"), transform, left, top)
        if reading.words:
            return reading
    return OcrPage()


def _call(args: list[str], data: bytes | None = None) -> subprocess.CompletedProcess[bytes]:
    env = {**os.environ, "OMP_THREAD_LIMIT": _THREADS, "OMP_NUM_THREADS": _THREADS}
    return subprocess.run(
        args, input=data, capture_output=True, check=True, timeout=_TIMEOUT, env=env
    )


def _parse(tsv: str, transform: Affine, left: int, top: int) -> OcrPage:
    by_line: dict[tuple[str, ...], list[Proposed]] = {}
    words: list[Proposed] = []
    for row in csv.DictReader(io.StringIO(tsv), delimiter="\t", quoting=csv.QUOTE_NONE):
        if row["level"] != "5" or not row.get("text", "").strip():
            continue
        x, y = int(row["left"]), int(row["top"])
        width, height = int(row["width"]), int(row["height"])
        if width <= 0 or height <= 0:
            continue
        box = _mapped(Box(x, y, x + width, y + height), transform, left, top)
        word = proposed(box, len(words), row["text"].strip(), confidence=float(row["conf"]) / 100)
        words.append(word)
        key = tuple(row[name] for name in ("block_num", "par_num", "line_num"))
        by_line.setdefault(key, []).append(word)
    groups = tuple(tuple(group) for group in by_line.values())
    return OcrPage(groups, tuple(words))


def _mapped(box: Box, transform: Affine, left: int, top: int) -> Box:
    corners = [
        apply_affine(transform.matrix, x - 0.5, y - 0.5)
        for x in (box.x0, box.x1)
        for y in (box.y0, box.y1)
    ]
    xs, ys = zip(*corners, strict=True)
    return Box(min(xs) + left + 0.5, min(ys) + top + 0.5, max(xs) + left + 0.5, max(ys) + top + 0.5)


def join_words(words: Iterable[Proposed], order: int) -> Proposed:
    parts = list(words)
    scores = [word.confidence for word in parts if word.confidence is not None]
    score = sum(scores) / len(scores) if scores else None
    return proposed(
        unite(bounds(word) for word in parts),
        order,
        " ".join(word.text for word in parts),
        confidence=score,
    )
