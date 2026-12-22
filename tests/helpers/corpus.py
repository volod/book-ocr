"""Find a projection's files the way a consumer does: by document key and publication history."""

from pathlib import Path

from book_ocr.contracts.keys import document_file_name
from book_ocr.recovery.publication.projection.history import HistoryState, read_history


def document_path(corpus: Path, key: str) -> Path:
    """The Markdown file of the document ``key`` names."""
    return corpus / document_file_name(key)


def history_path(corpus: Path) -> Path:
    """The publication history record of a corpus that holds one source."""
    (path,) = corpus.glob("publication-history-*.json")
    return path


def corpus_history(corpus: Path) -> HistoryState:
    """The history a later projection of the same source continues."""
    return read_history(history_path(corpus))
