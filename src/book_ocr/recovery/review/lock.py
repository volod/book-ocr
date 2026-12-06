"""Serialize queue and decision publication for one recovery run."""

import fcntl
import os
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from book_ocr.recovery.resolve.constants import REVIEW_DIRNAME


@contextmanager
def review_lock(run_dir: Path) -> Iterator[None]:
    if not run_dir.is_dir():
        raise ValueError(f"book-ocr run directory is missing: {run_dir}")
    path = run_dir / REVIEW_DIRNAME
    path.mkdir(parents=True, exist_ok=True)
    directory = os.open(path, os.O_RDONLY | os.O_DIRECTORY)
    try:
        fcntl.flock(directory, fcntl.LOCK_EX)
        yield
    finally:
        os.close(directory)
