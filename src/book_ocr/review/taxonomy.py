"""Page evidence and worksheet decisions for taxonomy proposals."""

from collections import defaultdict
from collections.abc import Iterator
from pathlib import Path

import numpy as np

from book_ocr.contracts.blocks import PageBlockLedger
from book_ocr.contracts.review import ReviewQueue, TaxonomyReviewEntry
from book_ocr.contracts.taxonomy import MappingDecision
from book_ocr.ontology.taxonomy_build import (
    current_alignment,
    registered_inputs,
    taxonomy_inputs_path,
)
from book_ocr.ontology.taxonomy_decisions import save_mapping_decision
from book_ocr.review.crops import crop_filename, review_crop
from book_ocr.review.io import queue_path, write_queue
from book_ocr.structure.io import structure_path


def taxonomy_review_inputs(run_dir: Path) -> Iterator[Path]:
    yield taxonomy_inputs_path(run_dir)
    inputs = registered_inputs(run_dir)
    if inputs:
        yield structure_path(run_dir)
    for spec in inputs:
        yield spec.path(run_dir)


def taxonomy_rows(run_dir: Path, pdf_link: str) -> dict[int, list[TaxonomyReviewEntry]]:
    record = current_alignment(run_dir)
    if record is None:
        return {}
    schemes = {item.scheme_id: item for item in record.schemes}
    rows: dict[int, list[TaxonomyReviewEntry]] = defaultdict(list)
    for item in record.mappings:
        page = item.evidence[0].pdf_page
        rows[page].append(
            TaxonomyReviewEntry(
                mapping=item,
                scheme=schemes[item.scheme_id],
                pdf_link=f"{pdf_link}#page={page}",
            )
        )
    return rows


def with_mapping_crops(
    rows: list[TaxonomyReviewEntry],
    ledger: PageBlockLedger,
    image: np.ndarray | None,
    folder: Path | None,
) -> list[TaxonomyReviewEntry]:
    if not rows or image is None:
        return rows
    regions = {block.block_id: block.region for block in ledger.blocks}
    crops: dict[str, str | None] = {}
    for row in rows:
        block_id = row.mapping.evidence[0].block_id
        if block_id in regions and block_id not in crops:
            crops[block_id] = review_crop(
                image, regions[block_id], crop_filename(block_id, 0, 0), folder
            )
    return [
        row.model_copy(update={"crop": crops.get(row.mapping.evidence[0].block_id)}) for row in rows
    ]


def apply_mapping_decision(
    run_dir: Path, queue: ReviewQueue, entry_id: str, action: str
) -> ReviewQueue:
    """Update a validated worksheet queue under the review lock."""
    if action not in ("accept-mapping", "reject-mapping"):
        raise ValueError("choose accept or reject for a taxonomy mapping")
    row = next(item for item in queue.taxonomy if item.entry_id == entry_id)
    verdict: MappingDecision = "accepted" if action == "accept-mapping" else "rejected"
    save_mapping_decision(run_dir, entry_id, verdict)
    updated = row.model_copy(update={"mapping": row.mapping.model_copy(update={"state": verdict})})
    entries = [updated if item.entry_id == entry_id else item for item in queue.taxonomy]
    result = queue.model_copy(update={"taxonomy": entries})
    write_queue(queue_path(run_dir), result)
    return result
