"""Strict, versioned records a recovery run writes and a consumer reads.

`base` holds the shared strict model bases. `run`, `blocks`, `classes`, `preprocess`, `resolve`,
`review`, `structure`, and `pilot_review` are the run families a resume reads back. `projection`,
`references`, and `markers` are the export boundary: everything a retrieval project needs to ingest
a projected book without importing anything else from this package. `catalog` lists every family
with its JSON Schema export.
"""
