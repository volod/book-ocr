# 0071 -- kn-ontology-library-extraction

## Work contract

````markdown
#### kn-ontology-library-extraction

The core leaves book-ocr: the isolated subpackage and its contracts become `kn_ontology` in the
`volod/kn-ontology` repository, with tests that need no recovery run.

1. Move the core with its git history where the template allows, and its tests and catalog.
2. Write `kn_ontology.testing`, an in-memory evidence source over synthetic Markdown documents
   with planted glossary terms, aliases, relationships, near-misses, a planted reference scheme,
   and a second source sharing concepts.
3. Port each moved test to that fixture, and commit the schemas.

- Serves: `kn-ontology-extraction` -- [Stage 4 kn-ontology library extraction](../design/spec.md#stage-4-kn-ontology-library-extraction)
- Agent status: CLEAR
- Requires: `kn-ontology-repository`
- Dependencies: none. Commits and pushes in `volod/kn-ontology` happen when the owner asks, as in
  any repository.
- User-visible outcome: kn-ontology installs from git without book-ocr. It is a typed library with
  committed schemas and synthetic fixtures that another project can test against.
- Scope boundary:
  - In scope: the code, tests, fixtures, schemas, and current-state docs in kn-ontology, and its
    plan entry closing the intake.
  - Out of scope: any behavior change, a command-line interface, a package-index release, the
    tag (the release task pins one), and book-ocr's own changes.
- Data and artifact paths: the kn-ontology checkout (`src/kn_ontology/`, `tests/`, `schemas/`,
  `docs/`). Here, a task record.
- Execution path: move and port in kn-ontology, run its `make ci`, then install it into a clean
  venv from its git commit and run a smoke import that builds an ontology from
  `kn_ontology.testing`.
- Acceptance gates:
  - kn-ontology's `make ci` passes on a pushed commit.
  - A clean venv with no book-ocr installs it with only `pydantic`, `rdflib`, and `pyyaml` as
    runtime dependencies.
  - Every assertion of a moved book-ocr test has a counterpart in kn-ontology, or stays in
    book-ocr as an adapter or end-to-end test. The record lists the mapping.
  - Its schemas match the exports in
    [record 0069](records/0069-kn-ontology-extraction-kn-ontology-record-contracts.md) byte for byte.
- Documentation target: kn-ontology's current-state docs. Here,
  [Source ontology](current/book-recovery/source-ontology.md) links to them.
````

## Implementation and decisions

The target checkout imports the core from `9ef2ea611d25172e3b14adc44c58c5271ec11ad1` and
keeps its template history. The source commit and original history provide file provenance.
The package identity is `kn-ontology`, importable as `kn_ontology`. The transferred models
and renderers retain their existing serialized names and identifiers. The target publishes
a versioned schema catalog and an in-memory Markdown fixture for downstream tests.

| Source assertions | Destination |
| --- | --- |
| `tests/knowledge/core/contracts/test_evidence.py` | `tests/contracts/test_evidence.py`, including all field and locator cases |
| Candidate list symbols, unresolved spans and blocks, fragmented evidence, and normalization in `tests/knowledge/core/candidates/test_readers.py` | `tests/candidates/test_readers.py` |
| Printed-index personal-name exclusion in `test_inverted_index_names_are_excluded_with_their_claims` | book-ocr's `tests/knowledge/apparatus/test_index_attribution.py` |
| Taxonomy normalization, evidence, and mapping ID stability in `tests/knowledge/core/taxonomy/test_match.py` | `tests/taxonomy/test_match.py` |

## Acceptance evidence

Status: accepted on 2026-12-07. The owner verified the standalone library and published
[`v1.0.0`](https://github.com/volod/kn-ontology/releases/tag/v1.0.0) at
`c14010b8456a58061c14a8d994dee3b37f655c61`.
[Published GitHub CI](https://github.com/volod/kn-ontology/actions/runs/47800182946)
passed on Python 3.12 and 3.13. With uv 0.13.7 and Python 3.12.16, a clean
`uv pip install "kn-ontology @ git+https://github.com/volod/kn-ontology@v1.0.0"`
installed with the three declared runtime dependencies and built the expected three concepts
from `kn_ontology.testing.planted_source`. All five exports from the installed catalog matched
the record 0069 schemas byte for byte.

In the earlier local check, `make ci` passed on Python 3.12.16 with 82 tests and 69
source files checked by mypy. Markdown and plan checks passed. The independent test suite builds
ontology, candidate, taxonomy, graph, corpus, vault, and lexicon results from synthetic Markdown.
A clean Python 3.12.16 installation of the built wheel declared exactly the three runtime
dependencies and built the planted ontology and mapping proposals. The executable code and
imports of 54 transferred core modules match the source after rewriting import paths.

All five schema exports match the originals and the SHA-256 values in
[the migration notes](../../releases/unreleased.md) byte for byte. The original core and
record migration tests in book-ocr passed (17 tests), as did its complete `make ci` (800 tests).
The target coverage report was 80.50%
with branch measurement enabled against its 90% release quality floor.

## Handoff

Publication closes the human-assisted task and satisfies the adoption prerequisite.
[Record 0072](0072-kn-ontology-extraction-book-ocr-kn-ontology-adoption.md) records
the combined plan transition and book-ocr's adoption checks.
