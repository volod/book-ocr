"""The run's review directory as the core's review store, and mapping verdicts kept in it."""

from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path

from book_ocr.knowledge.core.contracts.taxonomy import MappingDecision
from book_ocr.knowledge.core.taxonomy.decisions import DECISIONS_NAME, save_decision
from book_ocr.recovery.resolve.constants import REVIEW_DIRNAME
from book_ocr.recovery.review.lock import review_lock
from book_ocr.support.fsutil import write_record


@dataclass(frozen=True, slots=True)
class RunReviewStore:
    """Records under ``<run>/review/``, serialized by the run's review lock."""

    run_dir: Path

    def path(self, name: str) -> Path:
        return self.run_dir / REVIEW_DIRNAME / name

    def read(self, name: str) -> bytes | None:
        path = self.path(name)
        return path.read_bytes() if path.is_file() else None

    def write(self, name: str, text: str) -> None:
        write_record(text, self.path(name))

    @contextmanager
    def lock(self) -> Iterator[None]:
        with review_lock(self.run_dir):
            yield


def mapping_decisions_path(run_dir: Path) -> Path:
    return RunReviewStore(run_dir).path(DECISIONS_NAME)


def save_mapping_decision(run_dir: Path, mapping_id: str, verdict: MappingDecision) -> None:
    """Save under the review lock before updating the derived queue."""
    save_decision(RunReviewStore(run_dir), mapping_id, verdict)
