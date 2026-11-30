"""The source-grounded ontology of a recovered book: concepts, aliases, and relationships."""

from book_ocr.ontology.build import build_ontology, ontology_json, write_ontology

__all__ = ["build_ontology", "ontology_json", "write_ontology"]
