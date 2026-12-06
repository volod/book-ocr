"""Cite cross-check observations and tokenize resolved book text with source offsets."""

import hashlib
import re
from collections import defaultdict
from collections.abc import Iterator
from dataclasses import dataclass

from book_ocr.contracts.markers import MARKER
from book_ocr.contracts.ontology import EvidenceSpan
from book_ocr.contracts.recognition_review import FlagReason, RecognitionFlag
from book_ocr.knowledge.ontology.claims import Span
from book_ocr.knowledge.ontology.source import BookSource
from book_ocr.knowledge.ontology.terms import concept_key, singular_key

_WORD = re.compile(r"[^\W_]+")
_CONNECT = re.compile(r"[\s\-\u2010-\u2014]+")
_BOUNDARIES = re.compile(r"\n\s*\n")


def words(text: str) -> tuple[str, ...]:
    return tuple(match.group() for match in _WORD.finditer(concept_key(text)))


@dataclass(frozen=True, slots=True)
class Passage:
    span: Span
    tokens: tuple[re.Match[str], ...]
    keys: tuple[str, ...]

    def phrases(self, size: int) -> Iterator[tuple[int, tuple[str, ...]]]:
        for index in range(len(self.tokens) - size + 1):
            yield index, self.keys[index : index + size]

    def cite(self, start: int, size: int) -> list[EvidenceSpan]:
        left = self.tokens[start].start()
        right = self.tokens[start + size - 1].end()
        return self.span.doc.resolved(left, right, "statement", "recognition-cross-check")


class RecognitionText:
    def __init__(self, source: BookSource) -> None:
        self.docs = {doc.doc_id: doc for doc in source.docs}
        self.pages: dict[int, list[Passage]] = defaultdict(list)
        self.nodes: dict[str, set[int]] = defaultdict(set)
        for doc in source.docs:
            if doc.role == "index":
                continue
            for fragment in doc.fragments:
                if fragment.tainted:
                    continue
                span = Span(doc, fragment.char_start, fragment.char_end)
                self.pages[fragment.pdf_page].extend(_passages(span))
                if doc.role == "body":
                    self.nodes[doc.node_id].add(fragment.pdf_page)

    def text(self, row: EvidenceSpan) -> str:
        return self.docs[row.doc_id].text[row.char_start : row.char_end]

    def flag(
        self,
        reason: FlagReason,
        observed: str,
        expected: str,
        evidence: list[EvidenceSpan],
        *,
        target_page: int | None = None,
        context_digest: str = "",
        confusion: str | None = None,
        mapping_id: str | None = None,
    ) -> RecognitionFlag:
        fields = (
            reason,
            observed,
            expected,
            str(target_page),
            context_digest,
            confusion or "",
            mapping_id or "",
            *(row.model_dump_json() + self.text(row) for row in evidence),
        )
        digest = hashlib.sha256("\0".join(fields).encode("utf-8")).hexdigest()
        return RecognitionFlag(
            entry_id=f"lex-{digest}",
            reason=reason,
            observed=observed,
            expected=expected,
            evidence=evidence,
            target_page=target_page,
            confusion=confusion,
            mapping_id=mapping_id,
        )


def _passages(span: Span) -> Iterator[Passage]:
    doc = span.doc
    text = doc.text
    cursor = span.start
    for marker in MARKER.finditer(text, span.start, span.end):
        yield from _runs(doc_span=Span(doc, cursor, marker.start()))
        cursor = marker.end()
    yield from _runs(doc_span=Span(doc, cursor, span.end))


def _runs(doc_span: Span) -> Iterator[Passage]:
    doc = doc_span.doc
    tokens: list[re.Match[str]] = []
    for match in _WORD.finditer(doc.text, doc_span.start, doc_span.end):
        if doc.borders_marker(*match.span()):
            continue
        if tokens and not _phrase_separator(doc.text[tokens[-1].end() : match.start()]):
            yield _passage(doc_span, tokens)
            tokens = []
        tokens.append(match)
    if tokens:
        yield _passage(doc_span, tokens)


def _passage(span: Span, tokens: list[re.Match[str]]) -> Passage:
    return Passage(span, tuple(tokens), tuple(concept_key(match.group()) for match in tokens))


def _phrase_separator(text: str) -> bool:
    return _CONNECT.fullmatch(text) is not None and _BOUNDARIES.search(text) is None


def singular_phrase(tokens: tuple[str, ...]) -> tuple[str, ...]:
    return (*tokens[:-1], singular_key(tokens[-1]) or tokens[-1])
