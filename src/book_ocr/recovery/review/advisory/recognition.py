"""Advisory recognition rows and evidence-scoped worksheet decisions."""

from collections import defaultdict
from pathlib import Path
from typing import Annotated

from pydantic import Field, TypeAdapter

from book_ocr.contracts.recognition_review import (
    FLAG_ID,
    FlagVerdict,
    RecognitionFlag,
    RecognitionReviewEntry,
)
from book_ocr.contracts.review import ReviewQueue
from book_ocr.knowledge.ontology.build import write_record
from book_ocr.recovery.resolve.constants import REVIEW_DIRNAME
from book_ocr.recovery.review.io import queue_path, write_queue

_ADAPTER = TypeAdapter(dict[Annotated[str, Field(pattern=FLAG_ID)], FlagVerdict])


def flag_decisions_path(run_dir: Path) -> Path:
    return run_dir / REVIEW_DIRNAME / "recognition-decisions.json"


def _decisions(run_dir: Path) -> dict[str, FlagVerdict]:
    path = flag_decisions_path(run_dir)
    return _ADAPTER.validate_json(path.read_bytes()) if path.is_file() else {}


def flag_rows(
    run_dir: Path, flags: list[RecognitionFlag], pdf_link: str
) -> dict[int, list[RecognitionReviewEntry]]:
    decisions = _decisions(run_dir) if flags else {}
    rows: dict[int, list[RecognitionReviewEntry]] = defaultdict(list)
    for flag in flags:
        rows[flag.pdf_page].append(
            RecognitionReviewEntry(
                **flag.model_dump(),
                pdf_link=f"{pdf_link}#page={flag.pdf_page}",
                verdict=decisions.get(flag.entry_id, ""),
            )
        )
    return rows


def apply_flag_decision(
    run_dir: Path, queue: ReviewQueue, entry_id: str, action: str
) -> ReviewQueue:
    """Record the verdict under the review lock. It is never an OCR replacement."""
    if action not in ("confirm-flag", "reject-flag"):
        raise ValueError("choose confirm or reject for a recognition flag")
    decisions = _decisions(run_dir)
    if entry_id in decisions:
        raise ValueError("this recognition flag already has a decision")
    verdict: FlagVerdict = "confirmed" if action == "confirm-flag" else "rejected"
    decisions[entry_id] = verdict
    contents = _ADAPTER.dump_json(dict(sorted(decisions.items())), indent=2).decode("ascii")
    write_record(contents + "\n", flag_decisions_path(run_dir))
    entries = [
        row.model_copy(update={"verdict": verdict}) if row.entry_id == entry_id else row
        for row in queue.recognition
    ]
    result = queue.model_copy(update={"recognition": entries})
    write_queue(queue_path(run_dir), result)
    return result
