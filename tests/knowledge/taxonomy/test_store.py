"""The ontology review store uses the same filesystem lock as the worksheet."""

import fcntl
import os
from pathlib import Path

import pytest

from book_ocr.knowledge.taxonomy.decisions import RunReviewStore


def test_the_ontology_review_store_serializes_with_the_worksheet(tmp_path: Path) -> None:
    review = tmp_path / "review"
    review.mkdir()
    descriptor = os.open(review, os.O_RDONLY | os.O_DIRECTORY)
    try:
        with RunReviewStore(tmp_path).lock(), pytest.raises(BlockingIOError):
            fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
        fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
    finally:
        os.close(descriptor)
