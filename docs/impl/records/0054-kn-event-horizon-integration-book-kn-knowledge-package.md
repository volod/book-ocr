# 0054 -- book-kn-knowledge-package

## Work contract

```markdown
#### book-kn-knowledge-package

KN Event Horizon imports owner-supplied datasets as checksummed packages with a declared profile.
A recovered book has a corpus, an ontology, mappings, and a graph, but nothing bundles them with
the identity, rights, and digests KN's evidence model and snapshot identity need.

- Serves: `kn-event-horizon-integration` -- [Stage 3 KN Event Horizon integration](../design/spec.md#stage-3-kn-event-horizon-integration)
- Agent status: CLEAR
- Dependencies: The [per-book graph and Turtle exports](current/book-recovery/source-ontology.md#knowledge-graph-export),
  the [package contract](../design/kn-event-horizon.md#package-contract) and KN's
  prefetched-dataset package profile as its specification states it (KN task
  `prefetched-dataset-method`, open in that repository). No KN checkout is read.
- User-visible outcome: `book-ocr package <run-dir> --out <path> --licence <class>` and the
  Python API write one deterministic knowledge package with its manifest, and
  `book_ocr.testing` publishes a fixture package a consumer tests its import against.
- Scope boundary: in scope -- the manifest and package contract registered in
  `contracts/catalog.py`, the corpus and ontology members, the review summary, deterministic ZIP
  and directory forms, refusal of an unknown class, and the fixture. Out of scope -- KN's source
  configuration, mapping, and reconciliation, and any upload or network transfer.
- Data and artifact paths: `src/book_ocr/package/`, `src/book_ocr/contracts/`, regenerated
  `schemas/`, `src/book_ocr/testing/`, and packages under `$DATA_DIR/book-ocr/packages/`.
- Execution path: package the synthetic book, verify the manifest hashes, interrupt and resume,
  republish, and read the package through its public models only.
- Acceptance gates: `make ci` green. The package validates against its schema; every member
  hash verifies; republishing and resuming give the same package SHA-256; a `local-only` package
  records that class in the manifest and every member -- each projected document and the
  ontology, graph, SKOS, and mapping members, which carry printed labels and definitions but no
  class of their own today; markers stay marker tokens; the fixture reads without private names.
- Documentation target: [Library interface](current/book-recovery/library-interface.md).
```

The owner asked on 2026-12-02 to build the knowledge package as the next step toward the release
candidate that `book-contract-namespace` waits on.

## Implementation and decisions

The package format, guarantees, and entry points are in the
[knowledge package](../current/book-recovery/knowledge-package.md) topic page.

KN's prefetched-dataset profile was read from KN's specification (`docs/design/spec.md`,
"Prefetched datasets", at KN commit `f9976e8`). The profile accepts a local directory or ZIP,
and its snapshot identity covers the unpacked files. Unpacking refuses absolute and parent
paths, links, duplicate names, and oversize archives, and an unchanged SHA-256 is
`not_modified`. No KN code was read, and no test reads a KN checkout.

### What was built

- **`src/book_ocr/package/`** builds the package in a staging directory beside the target and
  moves it into place:
  - `project_corpus` writes the corpus into the staging directory.
  - `ontology.graph.knowledge_records` builds the ontology, the mappings, and the graph from
    one projection with the same options.
  - The review summary comes from the run's queue and the package corpus's marker rows.
  - Then come the manifest and the publication: a directory, or a ZIP through a `.partial`
    file.
- **`book_ocr.package.read_package`** and `verify_package` verify a directory or a ZIP. The
  `book-ocr package` and `book-ocr validate-package` commands wrap them, with the Make targets
  `book-ocr-package` and `book-ocr-validate-package`.
- **Contracts:** `KnowledgePackageManifest` (`book-ocr.knowledge-package`) and
  `BookReviewSummary` (`book-ocr.review-summary`) are registered, and so is `llb.pdf-citations`.
  That lets the manifest name the published schema digest of every member contract. Its URN
  keeps the `llb` namespace of its ID (`catalog.schema_urn`). There are now 28 families.
- **Fixture:** `book_ocr.testing.knowledge_package` (`write_fixture_package`,
  `planted_package_run`). The clean-venv wheel smoke writes and validates it through the
  installed wheel.

### Decisions

1. **The class on every member.** The ontology, mapping, and graph records gained an optional
   `licence` field (schemas regenerated in place at 1.0.0, before the first release). A run
   leaves it absent and serializes without it, so a run's own `ontology/` exports keep their
   bytes. `taxonomy_json` now drops absent fields, as the ontology and graph writers already
   did; no other mapping field can be absent. The SKOS scheme carries the class as
   `dcterms:accessRights`, with the `dcterms` prefix declared only then. The citation and
   references sidecars belong to their document, whose metadata sidecar carries the class.
2. **One projection for every member.** `current_alignment` always uses the default section
   cap and slug, so under any other options the run's own `taxonomy-mappings.json` would cite
   offsets the package corpus does not have. `build_knowledge_graph` now delegates to
   `knowledge_records`, which returns the ontology, the alignment, and the graph from the same
   projection. The package takes all three from it. A test shows the records equal the run's
   own records and its published mappings under the default options.
3. **A fixed member set.** `ontology/mappings.json` is written empty, never omitted, when no
   reference scheme is aligned, so KN's package profile can list the expected files.
4. **A stored ZIP.** Deflate output varies across zlib builds (zlib-ng, for one), so entries
   are stored. Timestamps (1980-01-01), modes (0644), and the creating system are fixed, the
   manifest comes first and the rest follow in path order, and there are no directory entries.
   The package SHA-256 is the manifest's SHA-256, the same for both forms. The archive
   SHA-256 is reported beside it, because KN's Drive path compares the file's SHA-256 before
   downloading.
5. **The run's page count.** The real-scan check showed the manifest calling a six-page pilot
   a 1,067-page book. `PackageSource.run_page_count` records the pages the run read; it cannot
   exceed the source page count.
6. **The review queue is required.** The summary's queue counts would be meaningless without
   it, so a run with no queue, or a queue built from another source, is refused by name.
   Packaging never writes to the run.
7. **The reader refuses what KN's unpacker refuses**, plus unlisted files and a class mismatch.
   It accepts a ZIP entry with no Unix file-type bits: a DOS or Windows tool writes plain files
   that way, and a first draft of the reader refused them as links.

## Acceptance evidence

Status: accepted on 2026-12-02. Host: the RTX PRO 3000 Blackwell laptop (Intel Core Ultra 7
265HX), CPython 3.12.3, CPU only except where a GPU run is named.

| Gate | Result |
| --- | --- |
| `make ci` | Format, lint, mypy (451 files), complexity, shell lint, 0 broken links, 0 plan and register findings, 28 contract families with 0 findings, and 708 tests passed |
| `make quality` | 91.19% branch coverage against the 90% floor; `contracts/package.py` at 100% with the refusal tests; Markdown lint; both distributions built |
| Wheel | `tests/wheel_smoke.py` in a fresh Python 3.12 venv outside the checkout wrote and validated the fixture package through the installed API and `validate-package`, with the earlier steps, in 9.6 s with a 291 MB peak |
| The package validates against its schema | The manifest and every member with a contract validate against the committed JSON Schemas (`jsonschema`), and through `read_current` in the reader |
| Every member hash verifies | `read_package` checks the SHA-256 and size of every listed member. A changed, missing, or unlisted member is refused, as are a parent path, a link, and a duplicate name in a ZIP |
| Republishing and resuming give the same SHA-256 | Republishing reports `unchanged` with the same archive SHA-256, and the directory form has the same package SHA-256. A publication interrupted during assembly left the existing target byte-identical, and the rerun was `unchanged`. A fresh target interrupted and rerun wrote the same archive SHA-256. A synthetic book killed mid-run and resumed packaged every corpus, record, Turtle, and summary member with the same SHA-256 as an uninterrupted run; the metadata sidecars differed only in the run id (and capture time when the runs fell in different seconds) |
| `local-only` on the manifest and every member | The manifest, all 5 document metadata sidecars, the ontology, mapping, graph, and summary records, and the SKOS scheme (`dcterms:accessRights`, parsed with rdflib) carry `local-only`. A member rewritten to another class is refused even with its digest updated |
| Markers stay marker tokens | The 3 `unresolved` tokens in the planted corpus equal the summary's marker counts. The synthetic book's summary holds `unresolved` and `page-failed` |
| The fixture reads without private names | `test_consumer_fixtures.py` reads the fixture through `book_ocr.package` and the contract models only, and no member or the manifest contains the host path it was built under |
| Unknown class | `public-domain` is refused, as are a target inside the run, an existing directory that is not a package (its file kept), and a run without a queue |

Each evidence span of the planted package opens in the package corpus: accepted concept, alias,
and relationship spans, proposal spans, mapping spans, and graph-edge spans. No accepted span
overlaps a marker token.

The six frozen-pilot pages of the handbook scan that the Stage 2 check had recovered with
MinerU Standard on the GPU (the consumer's mounted run) packaged as 33 members in 1.05 s with a
132 MB peak: 42 concepts, 5 relationships, 16 proposals, a 55-node and 15-edge graph, no queue
entry, and no marker. The ZIP was 621 KB. Republishing reported `unchanged`, both forms had one
package SHA-256 and verified, and the manifest records 6 of 1,067 pages. The package stays
under `$DATA_DIR`. No book content is in the repository.

What would overturn these results: a republication whose SHA-256 moves without a change to the
run or the options; an evidence span that names a document or offset outside the package corpus;
a member that drops the class.

## Handoff

- Plan: 11 tasks before (5 agent, 6 human), 10 after (4 agent, 6 human). The task left
  `kn-event-horizon-integration`, which stays `planned`, and its id left the `Requires` of
  `book-kn-consumer-acceptance` and `book-ocr-release-candidate`. The candidate now waits
  only on its own human step. `stage-1-finalization` lost its first step and was renumbered.
- The spec's Stage 3 section now names the review summary, the projection options, one
  projection for all members, the class on every member, and the ZIP's unpacking rules. The KN
  design's member table was updated to match.
- Not measured: a whole-book package. The release candidate's run on the target scan is where
  its size and time get measured.
