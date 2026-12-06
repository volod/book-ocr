"""Attach a shared block crop to worksheet entries backed by ontology evidence."""

from pathlib import Path

import numpy as np

from book_ocr.contracts.blocks import PageBlockLedger
from book_ocr.contracts.recognition_review import RecognitionReviewEntry
from book_ocr.contracts.review import TaxonomyReviewEntry
from book_ocr.recovery.review.crops import crop_filename, review_crop


def with_evidence_crops[T: (TaxonomyReviewEntry, RecognitionReviewEntry)](
    rows: list[T], ledger: PageBlockLedger, image: np.ndarray | None, folder: Path | None
) -> list[T]:
    if not rows or image is None:
        return rows
    regions = {block.block_id: block.region for block in ledger.blocks}
    crops: dict[str, str | None] = {}
    for row in rows:
        block_id = _block_id(row)
        if block_id in regions and block_id not in crops:
            crops[block_id] = review_crop(
                image, regions[block_id], crop_filename(block_id, 0, 0), folder
            )
    return [row.model_copy(update={"crop": crops.get(_block_id(row))}) for row in rows]


def _block_id(row: TaxonomyReviewEntry | RecognitionReviewEntry) -> str:
    spans = row.mapping.evidence if isinstance(row, TaxonomyReviewEntry) else row.evidence
    return spans[0].block_id
