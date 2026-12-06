"""Verify the corpus graph, its landing page and hubs, and every nested vault."""

from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path

from book_ocr.knowledge.core.contracts.corpus_graph import CorpusKnowledgeGraph, CorpusMembership
from book_ocr.knowledge.core.contracts.evidence import EvidenceSpan
from book_ocr.knowledge.core.corpus.graph import group_corpus
from book_ocr.knowledge.core.corpus.links import BOOKS_DIRNAME, CORPUS_GRAPH_FILENAME, book_folder
from book_ocr.knowledge.corpus.notes import HUBS_DIRNAME, corpus_notes
from book_ocr.knowledge.corpus.publication import read_book_publication
from book_ocr.recovery.publication.validate.check import validate_book
from book_ocr.recovery.publication.validate.text import block_anchor_names
from book_ocr.recovery.publication.validate.types import ValidationReport
from book_ocr.recovery.publication.vault.constants import CONTENT_DIRNAME, TOC_FILENAME


@dataclass(frozen=True, slots=True)
class CorpusValidation:
    graph: CorpusKnowledgeGraph
    pages: int
    book_links: int
    warnings: int


def validate_corpus(root: Path) -> CorpusValidation:
    """Validate an existing corpus without rewriting any of its files."""
    graph = CorpusKnowledgeGraph.model_validate_json((root / CORPUS_GRAPH_FILENAME).read_bytes())
    books = [root / book_folder(book.slug) for book in graph.books]
    _check_directory(root / BOOKS_DIRNAME, set(books))
    _check_artifacts(root, graph, books)
    members = _members_by_source(graph)
    pages, book_links, warnings = 0, 0, 0
    for book, vault in zip(graph.books, books, strict=True):
        if vault.is_symlink() or not (vault / TOC_FILENAME).is_file():
            raise ValueError(f"missing nested book contents: {book.slug}")
        report = validate_book(vault, write=False)
        _check_book(report, book.source_sha256)
        _check_evidence(report, members[book.source_sha256])
        pages += len(report.pages)
        book_links += len(report.context.links)
        warnings += len(report.warnings)
    return CorpusValidation(graph, pages, book_links, warnings)


def _check_artifacts(root: Path, graph: CorpusKnowledgeGraph, books: list[Path]) -> None:
    publications = [read_book_publication(path) for path in books]
    decisions = [hub.decision for hub in graph.hubs if hub.decision is not None]
    expected = group_corpus(publications, decisions)
    _check_directory(
        root / HUBS_DIRNAME, {root / HUBS_DIRNAME / f"{hub.hub_id}.md" for hub in expected.hubs}
    )
    for path, content in corpus_notes(expected).items():
        artifact = root / path
        if artifact.is_symlink() or artifact.read_bytes() != content:
            raise ValueError(f"corpus artifact differs from its book records: {path}")


def _members_by_source(graph: CorpusKnowledgeGraph) -> dict[str, list[CorpusMembership]]:
    members: dict[str, list[CorpusMembership]] = defaultdict(list)
    for hub in graph.hubs:
        for member in hub.members:
            members[member.source_sha256].append(member)
    return members


def _check_directory(directory: Path, expected: set[Path]) -> None:
    actual = set(directory.iterdir()) if directory.is_dir() else set()
    if directory.is_symlink() or actual != expected:
        raise ValueError(f"corpus contains missing or unexpected entries under {directory.name}")


def _check_book(report: ValidationReport, sha256: str) -> None:
    ctx = report.context
    if ctx.config.source.sha256 != sha256:
        raise ValueError(f"nested book vault refers to a different source: {ctx.render_book}")
    if not report.ok:
        first = report.findings[0]
        raise ValueError(
            f"nested book {ctx.render_book}: {len(report.findings)} finding(s); "
            f"{first.file}: {first.check}: {first.detail}"
        )


def _check_evidence(report: ValidationReport, members: list[CorpusMembership]) -> None:
    if not members:
        return
    ctx = report.context
    docs = {doc.rel: doc for doc in ctx.docs}
    notes = {note.file for row in members for span in row.evidence if (note := span.note)}
    anchors = {
        path: set(block_anchor_names(docs[path].body))
        for path in notes
        if path.startswith(f"{CONTENT_DIRNAME}/") and path in docs
    }
    for row in members:
        if row.note not in docs:
            raise ValueError(f"missing corpus member note for {row.concept_id}")
        if not all(
            _span_opens(span, anchors, ctx.config.source.page_count) for span in row.evidence
        ):
            raise ValueError(f"missing corpus membership evidence for {row.concept_id}")


def _span_opens(span: EvidenceSpan, anchors: dict[str, set[str]], page_count: int) -> bool:
    note, page = span.note, span.page
    return (
        note is not None
        and note.anchor in anchors.get(note.file, set())
        and page is not None
        and page.page <= page_count
    )
