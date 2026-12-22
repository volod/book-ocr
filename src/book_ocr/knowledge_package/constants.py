"""Member paths and archive settings of the knowledge package."""

from typing import Final

CORPUS_DIR: Final = "corpus"
ONTOLOGY_MEMBER: Final = "ontology/ontology.json"
SKOS_MEMBER: Final = "ontology/book.ttl"
MAPPINGS_MEMBER: Final = "ontology/mappings.json"
GRAPH_MEMBER: Final = "ontology/graph.json"
SUMMARY_MEMBER: Final = "review/summary.json"
IDENTITY_MEMBER: Final = "identity/document_identity.json"
ANCHORS_MEMBER: Final = "identity/content_anchors.json"

ZIP_SUFFIX: Final = ".zip"
# Each build stages in its own directory beside the target, named with this infix, and removes it.
STAGING_INFIX: Final = ".staging-"
# Where a directory target waits while its replacement moves in.
REPLACED_SUFFIX: Final = ".replaced"

# Stored, not deflated: deflate output varies across zlib builds, stored bytes do not.
ZIP_TIMESTAMP: Final = (1980, 1, 1, 0, 0, 0)
ZIP_FILE_MODE: Final = 0o100644
ZIP_UNIX_SYSTEM: Final = 3
ZIP_FILE_TYPE_MASK: Final = 0o170000
ZIP_REGULAR_FILE: Final = 0o100000
