"""Read one rendered book vault's records for the corpus, from the same snapshot as its notes."""

from pathlib import Path

from book_ocr.knowledge.core.contracts.corpus_graph import CorpusBook
from book_ocr.knowledge.core.contracts.ontology import BookOntology
from book_ocr.knowledge.core.contracts.taxonomy import BookTaxonomyMappings
from book_ocr.knowledge.core.corpus.graph import BookPublication, book_publication
from book_ocr.knowledge.core.layout import MAPPINGS_RELATIVE, ONTOLOGY_RELATIVE
from book_ocr.knowledge.vault.conventions import BOOK_VAULT
from book_ocr.recovery.publication.validate.load import read_render_manifest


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
    return book_publication(book, ontology, alignment, BOOK_VAULT, str(vault))
