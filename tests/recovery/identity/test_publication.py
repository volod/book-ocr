"""A planted edition publishes under one citation: vault, report, corpus, and package.

Nothing identifies the run before publication, so the vault render identifies it with the local
rules. Every artifact then carries that one citation, the vault folder is named from it, and a
re-render writes the same bytes.
"""

import json
from pathlib import Path

import pytest
import yaml

from book_ocr.contracts.scan_condition import scan_condition_name
from book_ocr.knowledge_package import read_package, write_package
from book_ocr.recovery.identity.record import read_identity
from book_ocr.recovery.pipeline.constants import METADATA_DIRNAME, PROCESSING_REPORT_FILENAME
from book_ocr.recovery.publication.projection.build import project_corpus
from book_ocr.recovery.publication.validate import validate_book
from book_ocr.recovery.publication.vault.build import build_vault
from book_ocr.recovery.publication.vault.constants import TOC_FILENAME
from book_ocr.testing.identity_book import latin_book, layout, recover_book

BOOK = latin_book()
CITATION = (
    "Example, A., & Sample, B. (Eds.). (2019). Lunar Relay Station Design: A Field Guide "
    "(2nd ed.). Orbit House Press. ISBN 9781234567897."
)
FOLDER = "lunar-relay-station-design-ed2-example-2019"
_REPORTS = frozenset({"metadata/processing_report.md", "metadata/validation.json"})


@pytest.fixture(scope="module")
def run(tmp_path_factory: pytest.TempPathFactory) -> Path:
    return recover_book(tmp_path_factory.mktemp("cited"), "full", {1: BOOK}, 1, layout(BOOK))


@pytest.fixture(scope="module")
def vault(run: Path) -> Path:
    assert read_identity(run) is None
    return build_vault(run)


def _properties(path: Path) -> dict[str, object] | None:
    text = path.read_text(encoding="utf-8")
    if not text.startswith("---\n"):
        return None
    loaded = yaml.safe_load(text.split("---", 2)[1])
    assert isinstance(loaded, dict)
    return loaded


def _files(root: Path) -> dict[str, bytes]:
    return {
        path.relative_to(root).as_posix(): path.read_bytes()
        for path in sorted(root.rglob("*"))
        if path.is_file() and not path.is_symlink()
    }


def test_the_vault_is_named_and_noted_by_the_citation(run: Path, vault: Path) -> None:
    identity = read_identity(run)
    assert identity is not None and identity.citation == CITATION
    assert vault == run / "vault" / FOLDER
    notes = [vault / TOC_FILENAME, *sorted((vault / "content").glob("*.md"))]
    assert len(notes) > 2
    for note in notes:
        matter = _properties(note)
        assert matter is not None and matter["citation"] == CITATION, note.name
        assert f" In: {CITATION} " in str(matter["extended_name"])
    toc = (vault / TOC_FILENAME).read_text(encoding="utf-8")
    assert f"# Contents\n\n{CITATION}\n" in toc
    # The generated lists and the page index name the book too; the knowledge notes keep the
    # properties their ontology profile defines.
    for name in ("01_List_of_Figures.md", "05_Pages.md"):
        matter = _properties(vault / name)
        assert matter is not None and matter["citation"] == CITATION, name
        assert f" In: {CITATION} " in str(matter["extended_name"])
    pages = _properties(vault / "05_Pages.md")
    assert pages is not None and str(pages["extended_name"]).startswith("Pages. In: ")


def test_the_report_carries_the_citation_and_a_rerender_repeats(run: Path, vault: Path) -> None:
    report = validate_book(vault, run)
    assert report.ok, [(item.check, item.file, item.detail) for item in report.findings]
    text = (vault / METADATA_DIRNAME / PROCESSING_REPORT_FILENAME).read_text(encoding="utf-8")
    assert f"- Citation: {CITATION}" in text and "- Identification level: `isbn`" in text
    payload = json.loads((vault / METADATA_DIRNAME / "validation.json").read_bytes())
    assert payload["citation"] == {"citation": CITATION, "level": "isbn"}
    before = {name: data for name, data in _files(vault).items() if name not in _REPORTS}
    identity = (run / METADATA_DIRNAME / "document_identity.json").read_bytes()
    assert build_vault(run) == vault
    assert {name: data for name, data in _files(vault).items() if name not in _REPORTS} == before
    assert (run / METADATA_DIRNAME / "document_identity.json").read_bytes() == identity


def test_the_corpus_and_the_package_carry_the_same_citation(
    run: Path, vault: Path, tmp_path: Path
) -> None:
    del vault  # rendered first: the projection finds a current identity and keeps it
    corpus = tmp_path / "corpus"
    project_corpus(run, corpus, "local-only")
    documents = sorted(corpus.glob("book-*.md"))
    assert documents
    for path in documents:
        meta = json.loads(path.with_name(path.name + ".metadata.json").read_bytes())
        assert meta["document_citation"] == CITATION and meta["identity_level"] == "isbn"
        assert path.read_text(encoding="utf-8").startswith("---\ntitle: ")
    identity = read_identity(run)
    assert identity is not None
    condition = json.loads((corpus / scan_condition_name(identity.source_sha256)).read_bytes())
    assert condition["document_citation"] == CITATION
    package = read_package(write_package(run, tmp_path / "book.zip", "local-only").path)
    assert package.manifest.schema_version == "2.1.0"
    assert package.manifest.identity is not None
    assert package.manifest.identity.citation == CITATION
    assert package.manifest.identity.folder_name == FOLDER
    assert package.manifest.settings.slug == FOLDER
