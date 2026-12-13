"""Read one rendered book vault's records for the corpus, from the same snapshot as its notes."""

from pathlib import Path

from kn_ontology.contracts.corpus_graph import CorpusBook
from kn_ontology.contracts.ontology import BookOntology
from kn_ontology.contracts.taxonomy import BookTaxonomyMappings
from kn_ontology.corpus.graph import BookPublication, book_publication
from kn_ontology.layout import MAPPINGS_RELATIVE, ONTOLOGY_RELATIVE

from book_ocr.knowledge.vault.conventions import BOOK_VAULT
from book_ocr.recovery.publication.validate.load import read_render_manifest
from book_ocr.recovery.publication.validate.text import split_front_matter
from book_ocr.recovery.publication.vault.constants import TOC_FILENAME
from book_ocr.recovery.publication.vault.notes.properties import CITATION_PROPERTY, read_yaml_text


def read_book_publication(vault: Path) -> BookPublication:
    """Read the records from the same rendered snapshot as the evidence notes."""
    manifest = read_render_manifest(vault)
    book = CorpusBook.model_validate(
        {"slug": manifest.get("book"), "source_sha256": manifest.get("source_sha256")}
    )
    ontology = BookOntology.model_validate_json((vault / ONTOLOGY_RELATIVE).read_bytes())
    mappings_path = vault / MAPPINGS_RELATIVE
    alignment = (
        BookTaxonomyMappings.model_validate_json(mappings_path.read_bytes())
        if mappings_path.is_file()
        else None
    )
    matter, _ = split_front_matter((vault / TOC_FILENAME).read_text(encoding="utf-8"))
    citation = read_yaml_text(matter.get(CITATION_PROPERTY, ""))
    return book_publication(book, ontology, alignment, BOOK_VAULT, str(vault), citation=citation)
