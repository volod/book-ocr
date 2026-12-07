# 0069 -- kn-ontology-record-contracts

## Work contract

```markdown
#### kn-ontology-record-contracts

The ontology family's records belong to book-ocr's namespace and carry book-only evidence fields
on every span. Another producer could not write them, and KN pins them as book-ocr's. The core
they move into is isolated and self-contained
([record 0068](records/0068-kn-ontology-extraction-kn-ontology-core-isolation.md)).

1. Move the five contracts (ontology, term candidates, taxonomy mappings, knowledge graph, and
   corpus graph) into the core under the `kn-ontology` namespace, as the
   [design's contracts](../design/kn-ontology.md#contracts) set out: the required span core, the
   closed `page` and `note` locators, and the index locator's printed page kept on the `index`
   source.
2. Define the rights class and the scheme verification vocabulary once in the core. The
   projection imports the rights class. The SKOS verification predicate becomes a named
   constant, replacing the string suffix in the scheme loader.
3. Give the core its own schema catalog, which book-ocr's catalog includes.
4. Move the knowledge package to schema `2.0.0`, with its manifest naming the `kn-ontology`
   contracts and the library version.

- Serves: `kn-ontology-extraction` -- [Stage 4 kn-ontology library extraction](../design/spec.md#stage-4-kn-ontology-library-extraction)
- Agent status: CLEAR
- Dependencies: none.
- User-visible outcome: The ontology, mapping, graph, candidate, and corpus records have a
  producer-neutral identity and evidence shape. The package declares the new contracts.
- Scope boundary:
  - In scope: the five contracts, the rights class and verification vocabulary, the catalog
    composition, the package manifest and version, the regenerated `schemas/`, and the records'
    readers and writers.
  - Out of scope: the projection, references, markers, scan condition, and recognition-review
    contracts, which keep their bytes; any vault change; and the new repository.
- Data and artifact paths: `src/book_ocr/knowledge/core/`, `src/book_ocr/contracts/`,
  `src/book_ocr/knowledge_package/`, `schemas/`, `src/book_ocr/testing/`, the
  [unreleased changes](../releases/unreleased.md), and a task record.
- Execution path:
  1. Change the contracts and run `make generate-contracts`.
  2. Rerun the captured outputs.
  3. Add a normalizing comparison test that maps the old span fields to the new locators and
     compares every record.
  4. Run `make ci`.
- Acceptance gates:
  - The drift check passes with `schemas/kn-ontology.*` present and the five `book-ocr.*`
    ontology-family schema folders removed.
  - The projection, references, markers, scan-condition, and recognition-review schema bytes are
    unchanged.
  - Every vault output is byte-identical. Every record differs only in schema identity and
    locator shape, which the normalizing test proves.
  - The package verifies at `2.0.0`, and the unreleased notes list each moved contract with its
    old and new identity and digest.
- Documentation target: [Knowledge package](current/book-recovery/knowledge-package.md) and
  [Source ontology](current/book-recovery/source-ontology.md).
```

## Implementation and decisions

- The core owns all five contracts and exports its own catalog. The book catalog composes
  that catalog with its own. The moved families start at `kn-ontology.*` schema `1.0.0`
  under new URNs. The existing record kinds and model names still identify the same contents.
- The required document range, role, and method work without locators. A span can carry one
  `page` and one `note` locator. A concept's `index` source carries the printed-page
  locators, including their fitted status. The book projection builds both evidence locators
  from its existing citation rows.
- The shared rights class feeds the projection, and taxonomy loading uses the full
  `SKOS_VERIFICATION_PREDICATE` IRI used by the KN reference exports. Both capture runs used
  the same planted schemes with that IRI, which isolates the contract changes from a change
  to the scheme file's checksum.
- The review queue keeps its flat book evidence rows. Its adapter also uses that evidence
  serialization for the recognition flag identity. The first comparison found a changed
  mapping field order and changed flag IDs. The final comparison verifies the original queue
  bytes and the regression test pins the original flag IDs.
- The manifest is at `2.0.0`. It declares the three ontology contracts the package carries
  and requires `kn_ontology_version`, set to `0.1.0` for the staging library. Verification
  checks the declared identities, versions, and schema digests, and the role and schema
  assigned to each member path. The standalone candidate and corpus records have no package
  member.

## Acceptance evidence

Status: accepted on 2026-12-06. The comparison ran from `7428efa` on `ob-kn-13-extraction`
with Python 3.12.16 and uv 0.13.7. It used the six-page planted ontology book and a synthetic
second edition with an altered glossary definition. Both books used CPU fixture engines.
The two captures used copies of the same prepared runs, preserving their run IDs and timestamps.

| Gate | Result |
| --- | --- |
| `make generate-contracts` and `make check-contracts` | 29 families, zero findings. Five `kn-ontology.*` schema folders replace the five old folders. The package schema is `2.0.0`. All 23 retained schema files match byte for byte, including the references, citations, scan condition, and review queue with its recognition rows. |
| Before and after capture via `tests/helpers/ontology_capture.py` | 560 files. 523 match byte for byte, including the reading and profile vault output apart from their embedded records, the review queues, and Turtle. All 8 symlinks have the same targets. The other files are 36 migrated records and one upgraded manifest. |
| `python -m pytest -q tests/knowledge/test_record_migration.py` | Each of the 36 regenerated records equals its baseline after converting only the schema identity and locator shape. The test covers the standalone, vault, corpus, and packaged records and checks the two recognition flag IDs. |
| Package validation | `make book-ocr-validate-package` verified the captured `2.0.0` directory with 26 members and all 6 pages. Tests check the ZIP, an old manifest version, an altered schema digest, and a member missing its required contract. |
| Release notes | The table records the previous and current schema ID, version, and SHA-256 for all five moved families and the package. |

A changed vault payload or link target, a changed retained schema, a normalized record
mismatch, or an invalid current package would overturn the corresponding result.

`make ci` passed with 800 tests, 544 source files checked by mypy, and zero contract,
documentation link, and plan findings. The sandbox refused socket creation for three loopback
survey tests. The approved rerun outside the sandbox passed the full suite.
`make lint-md` and `git diff --check` also passed.

## Handoff

The forward plan moves from 6 tasks (4 agent, 2 human) to 5 (3 agent, 2 human).
`kn-ontology-library-extraction` now depends on `kn-ontology-repository` alone and takes
the five schemas generated here. Adoption uses the post-migration capture as its byte baseline.
The `kn-ontology-extraction` capability stays planned until the library is extracted and
adopted. KN's staged import remains a final-release gate.
