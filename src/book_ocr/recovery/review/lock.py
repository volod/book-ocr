"""Serialize queue and decision publication for one recovery run."""

from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from book_ocr.recovery.resolve.constants import REVIEW_DIRNAME
from book_ocr.support.fsutil import directory_lock


@contextmanager
def review_lock(run_dir: Path) -> Iterator[None]:
    if not run_dir.is_dir():
        raise ValueError(f"book-ocr run directory is missing: {run_dir}")
    path = run_dir / REVIEW_DIRNAME
    path.mkdir(parents=True, exist_ok=True)
    with directory_lock(path):
        yield
