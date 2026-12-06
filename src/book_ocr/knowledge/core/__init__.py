"""The source-agnostic ontology core: what kn-ontology will hold once it leaves book-ocr.

It builds an evidence-grounded ontology, term candidates, taxonomy mappings, a knowledge graph,
cross-source grouping, their Obsidian views, and lexicon cross-checks from whatever a producer
supplies through the [port](port.py): an evidence source, vault conventions, and a review store.
It imports only the standard library, pydantic, rdflib, PyYAML, the ontology-family contracts,
and `book_ocr.contracts.base`; the layout test refuses anything else.
"""
