"""Commands that build and check the ontology and knowledge graphs."""

# Import order is the order `--help` lists the commands.
# isort: off
from book_ocr.cli.knowledge import (  # noqa: F401 -- each module registers its command
    ontology,
    term_candidates,
    align_taxonomy,
    knowledge_graph,
    corpus_graph,
    validate_corpus,
)
# isort: on
