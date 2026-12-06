"""Publish processed reading vaults together with their evidenced cross-book hubs."""

from collections.abc import Sequence
from pathlib import Path

from pydantic import TypeAdapter

from book_ocr.knowledge.core.contracts.corpus_graph import CorpusDecision, CorpusKnowledgeGraph
from book_ocr.knowledge.core.corpus.graph import group_corpus
from book_ocr.knowledge.core.corpus.links import CORPUS_GRAPH_FILENAME, local_wikis
from book_ocr.knowledge.corpus.notes import corpus_notes
from book_ocr.knowledge.corpus.publication import read_book_publication
from book_ocr.knowledge.corpus.tree import stage_book
from book_ocr.knowledge.corpus.validate import validate_corpus
from book_ocr.recovery.publication.validate.load import locate_run, read_render_manifest
from book_ocr.recovery.publication.vault.publish import OBSIDIAN_SETTINGS_DIRNAME, Asset, publish
from book_ocr.support.paths import resolve_data_dir

_DECISIONS = TypeAdapter(list[CorpusDecision])


def default_corpus_directory() -> Path:
    return resolve_data_dir() / "book-ocr" / "corpus"


def build_corpus(
    vaults: Sequence[Path], output: Path | None = None, *, decisions: Path | None = None
) -> CorpusKnowledgeGraph:
    """Build and validate a corpus before replacing the last successful publication."""
    target = output or default_corpus_directory()
    if target.is_symlink():
        raise ValueError(f"corpus output must be a directory: {target}")
    dest = target.resolve()
    sources = [path.resolve() for path in vaults]
    for source in sources:
        _check_source(source, dest)
    if decisions is not None and decisions.resolve().is_relative_to(dest):
        raise ValueError("keep the corpus decision input outside the generated corpus directory")
    reviewed = _DECISIONS.validate_json(decisions.read_bytes()) if decisions is not None else []
    publications = [read_book_publication(path) for path in sources]
    graph = group_corpus(publications, reviewed)
    files: dict[str, Asset] = dict(corpus_notes(graph))
    links: dict[str, Path] = {}
    for path, publication in zip(sources, publications, strict=True):
        stage_book(path, dest, publication.book.slug, files, links)
    publish(
        dest,
        files,
        links,
        check_destination=_check_destination,
        check_staged=_check_staged,
        reuse_unchanged=True,
    )
    return graph


def _check_source(source: Path, output: Path) -> None:
    if source.is_relative_to(output) or output.is_relative_to(source):
        raise ValueError("corpus output and its input book vaults must be separate directories")
    if local_wikis(source) is not None:
        raise ValueError("supply the standalone reading vault for each input book")
    run = locate_run(source, None, read_render_manifest(source))
    if run.is_relative_to(output):
        raise ValueError("corpus output must leave each source book's recovery run intact")


def _check_destination(path: Path) -> None:
    if (
        path.is_dir()
        and not (path / CORPUS_GRAPH_FILENAME).is_file()
        and any(child.name != OBSIDIAN_SETTINGS_DIRNAME for child in path.iterdir())
    ):
        raise ValueError(f"refusing to replace a directory that is not a book corpus: {path}")


def _check_staged(path: Path) -> None:
    validate_corpus(path)
