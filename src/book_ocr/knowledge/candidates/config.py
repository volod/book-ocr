"""book-ocr's candidate configuration: the core's, refusing a label that holds a marker token."""

from pathlib import Path

import yaml

from book_ocr.contracts.markers import MARKER_PREFIX
from book_ocr.knowledge.core.candidates.config import CandidateConfig as CoreCandidateConfig


class CandidateConfig(CoreCandidateConfig):
    """Enable a subset of term types and provide exact reference labels with their types."""

    @classmethod
    def unprintable(cls, label: str) -> bool:
        return MARKER_PREFIX in label


def load_candidate_config(path: Path | None) -> CandidateConfig:
    if path is None:
        return CandidateConfig()
    try:
        raw = yaml.safe_load(path.read_text(encoding="utf-8"))
    except yaml.YAMLError as exc:
        raise ValueError("invalid candidate configuration YAML") from exc
    return CandidateConfig.model_validate(raw)
