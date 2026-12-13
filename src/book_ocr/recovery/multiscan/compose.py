"""Copy each slot's winning page, byte for byte, into one merged source PDF.

The merged PDF holds the edition's pages in slot order. Each page is copied from its scan's
stored source, which is re-hashed first, so the plan's provenance names the exact bytes a page
came from. A printed page no scan holds is not invented: the merged scan lacks it as the inputs do.
"""

from pathlib import Path

from book_ocr.contracts.multiscan import (
    MERGE_PLAN_SCHEMA_ID,
    MULTISCAN_SCHEMA_VERSION,
    MergedPage,
    MergeInput,
    MergePlan,
)
from book_ocr.recovery.multiscan.compare import Compared
from book_ocr.recovery.multiscan.constants import MERGED_PDF, MERGED_SOURCE_DIRNAME
from book_ocr.recovery.pipeline.source import verify_source
from book_ocr.support.fsutil import sha256_file


def merged_pdf_path(out_dir: Path) -> Path:
    return out_dir / MERGED_SOURCE_DIRNAME / MERGED_PDF


def compose_merge(compared: Compared, out_dir: Path, override_reason: str = "") -> MergePlan:
    """Write the merged PDF under `out_dir` and return its plan (no run yet).

    ``override_reason`` is why inputs that are not one edition are merged anyway.
    """
    import pymupdf

    profiles = compared.profiles
    sources = [verify_source(profile.run_dir, profile.config.source) for profile in profiles]
    pages: list[MergedPage] = []
    target = merged_pdf_path(out_dir)
    target.parent.mkdir(parents=True, exist_ok=True)
    opened = [pymupdf.open(source) for source in sources]
    try:
        with pymupdf.open() as merged:
            for slot, ranking in zip(compared.alignment.slots, compared.ranked, strict=True):
                winner = slot.candidates[ranking.winner]
                index = winner.page.pdf_page - 1
                merged.insert_pdf(opened[winner.scan], from_page=index, to_page=index)
                pages.append(
                    MergedPage(
                        merged_page=len(pages) + 1,
                        slot_id=slot.slot_id,
                        printed=slot.printed,
                        scan=winner.scan,
                        source_sha256=profiles[winner.scan].config.source.sha256,
                        pdf_page=winner.page.pdf_page,
                        reason=ranking.reason,
                    )
                )
            merged.save(target, garbage=3, deflate=True, no_new_id=True)
    finally:
        for document in opened:
            document.close()
    return MergePlan(
        schema_id=MERGE_PLAN_SCHEMA_ID,
        schema_version=MULTISCAN_SCHEMA_VERSION,
        kind="book-ocr-merge-plan",
        inputs=[
            MergeInput(
                scan=index,
                label=profile.label,
                run_dir=str(profile.run_dir.resolve()),
                source_sha256=profile.config.source.sha256,
                citation=compared.record.scans[index].citation,
            )
            for index, profile in enumerate(profiles)
        ],
        pages=pages,
        merged_sha256=sha256_file(target),
        missing_everywhere=list(compared.record.missing_everywhere),
        relations=list(compared.record.relations),
        override_reason=override_reason,
    )
