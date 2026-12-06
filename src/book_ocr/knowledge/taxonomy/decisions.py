"""Persist evidence-scoped mapping verdicts outside the correction overlay."""

from pathlib import Path
from typing import Annotated

from pydantic import Field, TypeAdapter

from book_ocr.contracts.taxonomy import MAPPING_ID_PATTERN, MappingDecision
from book_ocr.knowledge.ontology.build import write_record
from book_ocr.recovery.resolve.constants import REVIEW_DIRNAME

_ADAPTER = TypeAdapter(dict[Annotated[str, Field(pattern=MAPPING_ID_PATTERN)], MappingDecision])


def mapping_decisions_path(run_dir: Path) -> Path:
    return run_dir / REVIEW_DIRNAME / "taxonomy-decisions.json"


def read_mapping_decisions(run_dir: Path) -> dict[str, MappingDecision]:
    path = mapping_decisions_path(run_dir)
    if not path.is_file():
        return {}
    return _ADAPTER.validate_json(path.read_bytes())


def save_mapping_decision(run_dir: Path, mapping_id: str, verdict: MappingDecision) -> None:
    """Save under the review lock before updating the derived queue."""
    decisions = read_mapping_decisions(run_dir)
    if mapping_id in decisions:
        raise ValueError("this taxonomy mapping already has a decision")
    decisions[mapping_id] = verdict
    text = _ADAPTER.dump_json(dict(sorted(decisions.items())), indent=2).decode("ascii")
    write_record(text + "\n", mapping_decisions_path(run_dir))
