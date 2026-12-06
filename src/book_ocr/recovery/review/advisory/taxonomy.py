"""Page evidence and worksheet decisions for taxonomy proposals."""

from collections import defaultdict
from collections.abc import Iterator
from pathlib import Path

from book_ocr.contracts.review import ReviewQueue, TaxonomyMapping, TaxonomyReviewEntry
from book_ocr.knowledge import registered_inputs, save_mapping_decision, taxonomy_inputs_path
from book_ocr.knowledge.core.contracts.taxonomy import BookTaxonomyMappings, MappingDecision
from book_ocr.recovery.document.structure.io import structure_path
from book_ocr.recovery.review.io import queue_path, write_queue


def taxonomy_review_inputs(run_dir: Path) -> Iterator[Path]:
    yield taxonomy_inputs_path(run_dir)
    inputs = registered_inputs(run_dir)
    if inputs:
        yield structure_path(run_dir)
    for spec in inputs:
        yield spec.path(run_dir)


def taxonomy_rows(
    record: BookTaxonomyMappings | None, pdf_link: str
) -> dict[int, list[TaxonomyReviewEntry]]:
    if record is None:
        return {}
    schemes = {item.scheme_id: item for item in record.schemes}
    rows: dict[int, list[TaxonomyReviewEntry]] = defaultdict(list)
    for item in record.mappings:
        mapping = TaxonomyMapping.from_located(item)
        page = mapping.evidence[0].pdf_page
        rows[page].append(
            TaxonomyReviewEntry(
                mapping=mapping,
                scheme=schemes[item.scheme_id],
                pdf_link=f"{pdf_link}#page={page}",
            )
        )
    return rows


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
