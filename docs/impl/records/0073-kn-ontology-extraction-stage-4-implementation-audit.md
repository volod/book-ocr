# Stage 4 implementation audit

## Work contract

````markdown
#### stage-4-implementation-audit (optional)

Each Stage 4 task proves its own step. The seams between them still need checking as a whole:
the port, the catalog composition, the package manifest's contract list, and the transitive
install.

- Serves: `kn-ontology-extraction` -- [Stage 4 kn-ontology library extraction](../design/spec.md#stage-4-kn-ontology-library-extraction)
- Agent status: CLEAR
- Dependencies: none.
- User-visible outcome: Every Stage 4 promise maps to a test, and every seam has an integration
  test that fails when the seam is broken.
- Scope boundary:
  - In scope: a property-to-test map of the Stage 4 section and its registry row, a logic review
    of the seams, and an integration test for each unpinned seam, shown once to fail with the
    seam broken on purpose.
  - Every finding is fixed here or in kn-ontology, or routed to a task.
  - Out of scope: new capability.
- Data and artifact paths: `tests/`, the kn-ontology checkout where a finding lands there, and a
  task record.
- Execution path: the
  [closing implementation audit](../guide/planning-workflow.md#closing-implementation-audit).
- Acceptance gates: the map covers every property of the Stage 4 section and registry row. Each
  new seam test is shown failing with the seam broken. `make ci` passes here and in kn-ontology.
- Documentation target: [Book recovery](current/book-recovery.md).
````

## Implementation and decisions

The package writer and verifier now derive the manifest's contract list from the member
roles and the manifest schema. The regression test computes the digests directly from the
committed schema files. It catches a bad digest even if the package writer and reader both
use that digest. The reader checks that a JSON member is an object before dispatching it to
the catalog. A malformed ontology member now produces the ordinary `validate-package`
failure with its path. The SKOS member is parsed as Turtle, and the one concept scheme must
carry the manifest's redistribution class. The prior text check could accept the expected
words in a comment and raised a decoding exception on invalid UTF-8. RDFLib already arrived
at runtime through kn-ontology and is now declared directly by book-ocr.

The aerospace handbook review found near-miss flags where the OCR accurately reproduced
printed typos. A new seven-page planted scan covers that case with an acknowledged typo and
a bound errata leaf. Previously the addendum appeared under Nomenclature. The heading
classifier now opens a separate Errata section. The original reading and the amendment have
their own page citations and vault anchors, and the errata's printed-page reference opens
the earlier page. Rejecting the flag survives resume and rebuild, leaves the OCR decision
file absent, and supplies no new ontology relationship. The usage guide explains separate
publisher errata sheets and edition-specific citation.
[Handbook review](https://github.com/volod/book-ocr/blob/v2.0.0/docs/impl/records/0063-pdf-source-ontology-book-ontology-vault-review.md)

The fixes landed in book-ocr. The audit used the published kn-ontology tag `v1.0.0`,
`c14010b8456a58061c14a8d994dee3b37f655c61`, and also ran CI in the local development
checkout. The dependency and lock keep the published reference.

## Property-to-test map

| Stage 4 property | Verification |
| --- | --- |
| Claims, definitions, aliases, and asserted relationships require resolved source evidence | `tests/knowledge/ontology/test_source.py` compares accepted records with planted gold and the projection. The standalone `tests/ontology/test_assemble.py` and `test_apparatus.py` exercise the same rules on synthetic Markdown. |
| Term-candidate patterns produce reviewable evidence | `tests/knowledge/candidates/test_candidates.py` checks typed precision and recall, methods, offsets, and agreement between the CLI, vault, and API. Standalone `tests/candidates/test_readers.py` exercises marker exclusion, typed list patterns, and proposer evidence. |
| Reference-scheme loading, verification, mapping proposals, and explicit decisions | `tests/knowledge/taxonomy/test_alignment.py` checks pinned CSV and Turtle, the shared verification predicate, worksheet accept and reject, and republication. Standalone `tests/taxonomy/test_input.py` and `test_match.py` check malformed or changed evidence. |
| The term subgraph and SKOS export preserve edge types and reviewed mappings | `tests/knowledge/graph/test_graph.py` checks the planted term, structural, mention, and mapping edges with source links. Standalone `tests/graph/test_native.py` and `test_terms.py` check SKOS and graph fidelity. |
| Cross-source grouping depends on accepted evidence or a verdict | `tests/knowledge/corpus/test_corpus_graph.py` and standalone `tests/corpus/test_graph.py` exercise grouping and publication after a membership changes. |
| Four Obsidian profiles render and validate without changing the reading text | `tests/knowledge/vault/test_profiles.py`, standalone `tests/vault/test_profiles.py`, the wheel smoke, and the historical replay cover Core, Tag Ontology, Open Ontologies, and Ontomark. |
| Lexicon cross-checks remain advisory | `tests/knowledge/recognition/test_cross_check.py` verifies the OCR confusion adapter, evidence links, accepted reference labels and queue verdicts. The printed-typo regression verifies resume behavior. Standalone `tests/lexicon/test_flags.py` covers the flag rules. |
| Standalone owns five ontology-family contracts, rights, and verification vocabulary | `tests/contracts/test_catalog.py` compares all five schema exports byte for byte with the standalone catalog. The package tests check standalone model identity and rights propagation. `test_only_the_kn_iri_supplies_verification` pins the predicate. |
| The evidence port carries projection offsets, marker spans, and page and note locators | `tests/knowledge/ontology/test_evidence_port.py` drives a whole-block marker from the ledger to the ontology. `test_every_accepted_span_is_resolved_text_in_the_corpus` and `test_every_package_anchor_opens_in_the_release_vault` compare offsets and locators with publication. |
| Vault conventions and review store belong to the producer | `tests/knowledge/vault/test_locator_navigation.py` checks read and fitted folios, split notes, and printed locators. `tests/knowledge/taxonomy/test_store.py` holds the store lock and checks contention on the worksheet directory. The worksheet round trip checks the persisted verdict. |
| Book-specific adapters, nested vaults, commands, and packaging stay in book-ocr | `tests/test_package_layout.py` checks domain imports and the removed staging core. The apparatus, structural graph, corpus and package tests check book-specific behavior, and `tests/wheel_smoke.py` runs the installed commands. |
| The library runs independently on in-memory evidence, without producer types or dependencies | The published release's clean `make ci` exercises synthetic Markdown through the port. AST checks across 74 Python modules found no book-ocr imports, and an isolated interpreter resolved no book-ocr package. |
| The extraction excludes general contract tooling, a reasoner, editing service, model calls, and linear-artifact ordering | Scope check of the published library's modules, runtime dependencies, and entry points. Its dependencies are Pydantic, RDFLib, and PyYAML, and its published metadata registers no command. Ordering research belongs to the standalone checkout's later plan. |
| A consumer resolves the runtime Git dependency transitively and a conflicting direct pin fails | `tests/test_install_metadata.py` ties installed runtime metadata to `uv.lock`. The scratch Git consumer and clean-wheel runs below check resolution. The final release and consumer re-pins stay under `book-ocr-release-finalization`. |
| Package schema 2.0.0 advertises the names, versions, and digests of the contracts it ships | `test_the_manifest_names_the_run_the_contracts_and_every_member` verifies the package against the committed schema bytes. Reader checks exercise an old version, a missing contract, a damaged digest, a wrong member contract, an invalid JSON shape, and unreadable or mismatched SKOS. |
| Synthetic vault bytes and accepted content survive extraction, with only schema and locator changes in migrated records | `tests/knowledge/test_record_migration.py` compares 36 normalized records and both recognition flags against the pre-move capture. The replay compares vaults, schemes, review, and package against the post-migration capture in record 0069. |
| The two negative-result stop conditions would block extraction | A producer import or type would overturn the boundary checks. A difference in the normalized records, vault bytes, or link targets would overturn replay parity. Both conditions were checked on the shipped extraction. |

## Broken-seam checks

The first seven changes were injected into private bind mounts and their targeted pytest
invocations exited 1. The SKOS tests failed against the original verifier before the fix.

| Deliberately broken behavior | Assertion that failed |
| --- | --- |
| Send a low-confidence fragment through the port as untainted | The ontology accepted the planted `velocity change` concept. |
| Bypass the review-store lock | A second exclusive lock on the worksheet directory succeeded. |
| Dispatch an ontology member to a structurally identical local subclass | The public reader returned a local class instead of the standalone `BookOntology` model. |
| Use a zero digest for `kn-ontology.ontology` in both writer and reader | The emitted digest differed from the hash of the committed schema. |
| Remove the runtime `Requires-Dist` from installed package metadata | The locked Git reference was absent from the runtime requirements. |
| Remove Errata from the standalone heading classifier | The amendment's cited note was Nomenclature. |
| Dispatch the JSON array before checking its shape | The validator raised an attribute error and printed no member-level rejection. |
| Verify the Turtle rights by text search | The package passed with the expected words in a comment and a different class on the concept scheme. Malformed Turtle, invalid UTF-8, and a missing concept scheme also failed to produce the appropriate validation errors. |

## Acceptance evidence

Run on 2026-12-07 on x86-64 Linux with Python 3.12.16 and uv 0.13.7. The replay used the
two six-page planted books, prepared runs, and reference schemes from
[record 0069](https://github.com/volod/book-ocr/blob/v2.0.0/docs/impl/records/0069-kn-ontology-extraction-kn-ontology-record-contracts.md).
The source-typo
case used synthetic text. The audit ran no model or GPU stage and used the earlier handbook
review as reference evidence.

| Gate | Result |
| --- | --- |
| Post-migration replay | Ran `tests/helpers/ontology_capture.py` over a private copy of the prepared inputs mounted at their original paths. All 552 files were byte-identical and all 8 symlinks matched their targets. The first copy had dereferenced source links; repeating from the prepared inputs with links intact gave exact parity. |
| Scratch consumer | `uv sync --python 3.12` on a consumer with only the book-ocr Git reference at `ddb3232` installed kn-ontology at the published commit. `uv lock --python 3.12` also passed with a matching direct tag and failed with conflicting URLs when the consumer pinned `121e6feac75a842ea04280d89e992fe876e76a01`. The kn-ontology runtime requirement is identical on the audited tree. |
| Installed wheel | `make build`, then `uv pip install` with that wheel as the sole requirement in a fresh venv and `python -I tests/wheel_smoke.py` from an empty working directory. The suite recovered the 21 planted concepts and 39 graph edges, validated all four profiles, and verified the 26-member package. Native, raster, and mixed PDF controls passed using the CPU hybrid route with Tesseract 5.5.0. |
| kn-ontology CI | `make bootstrap ci` at the published commit in a standalone environment and `make ci` in the local checkout at `121e6fe` each passed 123 tests, typing, lint, schema checks, and planning checks. |
| book-ocr CI and quality | `make -j2 ci quality` passed 795 tests in each suite with 91.61% branch-enabled coverage against the 90% floor. Formatting, lint, typing, complexity, shell lint, docs, all 29 contract families, and both distribution builds passed. |

## Handoff

The shipped status of `kn-ontology-extraction` carries the completed audit. The plan moves
from 2 tasks (1 agent, 1 human) to 1 (0 agent, 1 human).
`book-ocr-release-finalization` still owns the release build, target-scan vault checks,
tag, and consumer re-pins.
