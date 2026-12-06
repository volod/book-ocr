"""The candidate type filter and the operator's reference labels."""

import re
from collections.abc import Iterator
from pathlib import Path
from typing import Self, get_args

import yaml
from pydantic import Field, model_validator

from book_ocr.contracts.base import StrictRow
from book_ocr.contracts.markers import MARKER_PREFIX
from book_ocr.contracts.term_candidates import TermType
from book_ocr.knowledge.ontology.claims import Span
from book_ocr.knowledge.ontology.terms import concept_key

TERM_TYPES: tuple[TermType, ...] = get_args(TermType)
_TOKEN = re.compile(r"[\w\u0300-\u036f]+|[^\w\s]")


class CandidateConfig(StrictRow):
    """Enable a subset of term types and provide exact reference labels with their types."""

    enabled_types: list[TermType] = Field(default_factory=lambda: list(TERM_TYPES))
    gazetteer: dict[str, TermType] = Field(default_factory=dict)

    @model_validator(mode="after")
    def _unique_inputs(self) -> Self:
        if len(set(self.enabled_types)) != len(self.enabled_types):
            raise ValueError("candidate types must be unique")
        keys = [concept_key(label) for label in self.gazetteer]
        if not all(keys) or any(MARKER_PREFIX in label for label in self.gazetteer):
            raise ValueError("gazetteer labels must be nonempty printed terms")
        if len(set(keys)) != len(keys):
            raise ValueError("gazetteer labels must be unique after normalization")
        return self


def load_candidate_config(path: Path | None) -> CandidateConfig:
    if path is None:
        return CandidateConfig()
    try:
        raw = yaml.safe_load(path.read_text(encoding="utf-8"))
    except yaml.YAMLError as exc:
        raise ValueError("invalid candidate configuration YAML") from exc
    return CandidateConfig.model_validate(raw)


class Gazetteer:
    """Match normalized reference labels against whole tokens with original offsets."""

    def __init__(self, labels: dict[str, TermType]) -> None:
        self.labels = {concept_key(label): kind for label, kind in labels.items()}
        self.sizes: dict[str, int] = {}
        self.lengths: dict[str, set[int]] = {}
        for key in self.labels:
            tokens = _TOKEN.findall(key)
            self.sizes[key] = len(tokens)
            self.lengths.setdefault(tokens[0], set()).add(len(tokens))

    def matches(self, span: Span) -> Iterator[tuple[Span, TermType]]:
        if not self.labels:
            return
        text = span.text
        tokens = list(_TOKEN.finditer(text))
        for index, token in enumerate(tokens):
            for size in sorted(self.lengths.get(concept_key(token.group()), ())):
                last = index + size - 1
                if last >= len(tokens):
                    continue
                start, end = token.start(), tokens[last].end()
                key = concept_key(text[start:end])
                if self.sizes.get(key) == size:
                    yield Span(span.doc, span.start + start, span.start + end), self.labels[key]
