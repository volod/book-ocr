# Knowledge Package

One directory or ZIP that a knowledge base imports as a prefetched dataset: the projected corpus
with its scan-condition record, the source ontology, its SKOS scheme, the reference-taxonomy
mappings, the knowledge graph, a review summary, and a manifest that names every other file by
its SHA-256. The contract between
book-ocr and KN Event Horizon is the
[package contract](../../../design/kn-event-horizon.md#package-contract).
[Stage 3 specification](../../../design/spec.md#stage-3-kn-event-horizon-integration)

## Members

| Path | Role | Contract | Holds |
| --- | --- | --- | --- |
| `manifest.json` | the manifest | `book-ocr.knowledge-package` | Package schema and version, book-ocr and kn-ontology versions, the published schema digest of every member contract, the digest of the key registry its keys were derived under, the source SHA-256, its page count and the pages the run read, the declared class, language, run id, capture time, the projection options (section cap, slug, and the digests of a reference grammar or term configuration), and each member's path, role, contract, SHA-256, and size |
| `corpus/<key>.md` | `document` | none | A projected document, named by its [document key](corpus-projection.md#document-keys); an unresolved span stays a `{{book-ocr-marker:...}}` token |
| `corpus/<key>.citations.json` | `citations` | `llb.pdf-citations` | The PDF page and character span of every character |
| `corpus/<key>.md.references.json` | `references` | `book-ocr.references` | Printed citations, index lines, hierarchy place |
| `corpus/<key>.md.metadata.json` | `metadata` | none | The governance sidecar, with the class as `licence` |
| `corpus/scan-condition-<source-sha256>.json` | `scan-condition` | `book-ocr.scan-condition` | Each page the scan repeats with its first copy, each run of printed pages it lacks with the contents chapters inside, and the other [scan and book defects](scan-defects.md) ([fields](corpus-projection.md#scan-condition)); its rows are empty, never absent, for a clean scan |
| `corpus/publication-history-<source-sha256>.json` | `publication-history` | `book-ocr.publication-history` | Every part, revision, and publication of one named history, and which publications are current ([history](corpus-projection.md#publication-history)) |
| `corpus/segmentation-<sha256>.json` | `segmentation` | `book-ocr.segmentation` | One descriptor for each segmentation the history names: which source blocks each part holds |
| `ontology/ontology.json` | `ontology` | `kn-ontology.ontology` | Accepted concepts, aliases, relationships, and open proposals |
| `ontology/book.ttl` | `skos` | none | The SKOS scheme, with the class as `dcterms:accessRights` and the manifest's citation as `dcterms:bibliographicCitation` |
| `ontology/mappings.json` | `mappings` | `kn-ontology.taxonomy-mappings` | Reference-scheme mappings with their review state; empty when no scheme is aligned |
| `ontology/graph.json` | `graph` | `kn-ontology.knowledge-graph` | Nodes and evidenced edges |
| `review/summary.json` | `review-summary` | `book-ocr.review-summary` | Queue entries, open entries, and open markers by reason per page, open mappings and flags |
| `identity/document_identity.json` | `identity` | `book-ocr.document-identity` | The run's identity record: citation, level, folder name, fields with evidence, text key |
| `identity/content_anchors.json` | `anchors` | `book-ocr.content-anchors` | The anchors the text key was drawn from, so a consumer can relate two results |

The member set is fixed, so a consumer's package profile can list it: seven fixed paths, the
scan condition and publication history named by the source digest the manifest carries, the
segmentation descriptors that history names, and its current documents with their sidecars. The
ontology, mapping,
and graph records carry an optional `licence` field that a run leaves absent and the package
sets. Packaging leaves the run's own `ontology/` files untouched.

The manifest is `book-ocr.knowledge-package` schema `3.0.0`, the only version this release
writes or reads. The reader refuses any other version and names both; package the run again to
replace it. The `identity` block holds the citation, level, folder name, primary ISBN, and text
key, and the package's default slug is the folder name
([published citation](citation.md#published-citation)). `key_registry_sha256` is the digest of
the registry snapshot that the `bdoc`, `book`, and `bpub` keys and kn-ontology's keys were
derived under. The `kn_ontology_version` field
records the installed Python distribution version. It also records the identities, versions,
and digests of the ontology, taxonomy mappings, and knowledge graph under `kn-ontology.*`.
The reader checks the declared schemas against its catalog and
each member's role and contract against its path. The term-candidate and corpus-graph contracts
are standalone exports.

## Key registry manifest

[`registry/key-registry.json`](../../../../registry/key-registry.json) is the registry snapshot
behind `key_registry_sha256`: every kn-ontology and book-ocr kind with its code, recipe, and
reviewed vectors. The file holds the canonical bytes of `REGISTRY` with no final newline, so its
SHA-256 is the pinned digest. A consumer loads it with kn-ontology's `Registry.read(data, digest)`
and checks or derives keys without book-ocr. The package carries the digest only.
`src/book_ocr/contracts/registry_file.py` writes and checks the file, `make generate-contracts`
refreshes it, and `make check-contracts` refuses drift.

## Guarantees

- **One projection.** The corpus, its scan condition, the ontology, the mappings, and the graph
  come from one projection of the run with one set of options
  (`book_ocr.knowledge.graph.build.knowledge_records`), so every evidence span names a package
  document and offsets inside it. The run's published
  `taxonomy-mappings.json` is always built with the default cap and slug; the package rebuilds
  the mappings with the package's options instead.
- **The class on every member.** The manifest, every document's metadata, the five records, and
  the SKOS scheme carry the declared class. `validate-package` parses the Turtle and checks
  `dcterms:accessRights` on its sole concept scheme. It refuses unreadable Turtle or a class
  that differs from the manifest's.
- **Deterministic bytes.** Canonical JSON, members in path order, and a ZIP stored uncompressed
  with fixed timestamps and modes (deflate output varies across zlib builds). The package
  SHA-256 is the manifest's SHA-256; it is the same for the directory and the ZIP form.
  Republishing writes nothing and reports `unchanged`.
  The previous history is part of the input: the same run with the same history gives the same
  package. Every text member is UTF-8 without a BOM, with LF line endings and one final newline,
  on every platform.
- **Atomic publication.** Each build stages in its own hidden directory beside the target, so two
  builds never share one, and publishes under a lock on the parent directory. An interrupted run
  leaves the target as it was, and the next run discards what a dead build left. An existing target
  that is not a package is refused, never replaced.
- **What a consumer's unpacker refuses, the reader refuses.** `read_package` rejects a missing,
  changed, or unlisted member, an absolute or parent path, a link, a directory entry, and a
  duplicate name, and validates every member that has a contract. JSON members must contain
  objects. The manifest lists its own schema and every supported member schema, with each
  version and the SHA-256 of its canonical schema export.
- **The member set is fixed.** A manifest that agrees with its files is not enough: the reader
  requires the seven fixed members, exactly one scan-condition record and one publication history
  named for the manifest's source, the citations, references, and metadata sidecars of every
  document, and a document for every sidecar. The metadata sidecar is the only member that binds
  a document to the class, so a package without it is refused.
- **The scan condition is this scan's.** Its record comes from the projection, so it is the one
  the vault's callouts are worded from. The reader refuses a record whose source digest or page
  count differs from the manifest's, or that names a page past that count. A page the scan
  repeats keeps its text in the corpus; the record names its first copy, so a consumer counts
  it once.
- **Every document key reproduces.** The history gives each part's key from the source, the
  segmentation, the node, and the part index, and each revision's key from the part and the
  document's own bytes. The reader derives them again and refuses a package whose documents are
  not exactly the history's current ones, a missing or unnamed segmentation, and a metadata
  sidecar that names another publication.
- **A history is continued, never reset.** `--history` names the package or history record to
  continue. A build over a package that already has a history is refused when the new history
  would drop or fork a published row, which is what a build without `--history` does once a text
  has changed. A new independent history needs its own `--history-id` and its own target.
- **References are typed.** A document reference in any record must be a `book` key of a document
  in the package. The reader refuses a `bdoc` or `bpub` key, a file name, or a path there.
- **Names are safe on every file system.** Two members that differ only by case are refused before
  writing and when read.
- **One citation.** The identity member equals the manifest's block. Every
  metadata sidecar and the scan condition name its citation, every document opens with its
  extended name, and the sole SKOS concept scheme carries that exact citation as its only
  `dcterms:bibliographicCitation`. The reader enforces these checks even when a modified
  member's digest matches the manifest.
- **One text key.** The anchors member agrees with the identity record's anchor count and
  sampling parameters. When a text key is present, its tokens come from the smallest hashes
  in that member.
- **The package moves exactly when its content does.** It is rebuilt from its own projection, so
  rewriting the run's own ontology exports leaves it byte-identical. A review decision moves it
  twice: before the next `resolve` only `review/summary.json` changes (the entry is closed, the
  marker still counted); after it the document, its sidecars, and the records change.

## API, commands, and fixture

| Entry point | What it does |
| --- | --- |
| `book_ocr.knowledge_package.write_package(run_dir, out, licence, language=..., section_cap=..., slug=..., reference_grammar=..., candidate_config=..., history=..., history_id=...)` | Write the package; returns the path, manifest, package SHA-256, archive SHA-256, and whether anything changed |
| `book_ocr.knowledge_package.read_package(path)`, `verify_package(path)` | Verify a directory or ZIP and return the package (manifest and member bytes) or its manifest; `PackageError` names every problem |
| `book-ocr package <run-dir> --out <path> --licence <class> [--history <package or record>] [--history-id <name>]` | The command; `BOOK_HISTORY` and `BOOK_HISTORY_ID` in make; `make book-ocr-package` defaults the target to `$DATA_DIR/book-ocr/packages/<run>.zip` |
| `book-ocr validate-package <path>` | Exit 1 when the package does not verify; `make book-ocr-validate-package` |
| `book_ocr.testing.knowledge_package.write_fixture_package(root, licence=..., archive=...)` | The planted six-page ontology book, recovered, aligned to two planted schemes, queued, and packaged on the CPU |
| `book_ocr.testing.scan_condition_pages.write_condition_package(root, licence=..., archive=...)` | A sixteen-page planted book whose scan repeats five pages and lacks three printed pages with a contents chapter inside them, packaged on the CPU |

The package needs a document structure and a review queue built from the same source; it
refuses a run without them. It projects into its own staging directory, so the run is never
changed.

| Path | Role |
| --- | --- |
| `src/book_ocr/knowledge_package/build.py` | Assembly, the manifest, and the class stamp |
| `src/book_ocr/knowledge_package/members.py` | Member roles and the contract digests |
| `src/book_ocr/knowledge_package/identity.py` | The identity block and the citation checks for the identity records, corpus, and scan condition |
| `src/book_ocr/knowledge_package/history.py` | The history a package carries, and its corpus against it |
| `src/book_ocr/knowledge_package/references.py` | The kinds each record's document references accept |
| `src/book_ocr/knowledge_package/summary.py` | The review summary |
| `src/book_ocr/knowledge_package/archive.py`, `publish.py` | The deterministic ZIP, the safe reader, and atomic publication |
| `src/book_ocr/knowledge_package/verify.py` | `read_package` and `verify_package` |
| `src/book_ocr/contracts/keys.py` | The `bdoc`, `book`, and `bpub` kinds, their recipes, and their reviewed vectors |
| `src/book_ocr/contracts/registry_file.py` | The published registry manifest and its drift check |
| `src/book_ocr/contracts/publication.py`, `segmentation.py` | `PublicationHistory` and `Segmentation` |
| `src/book_ocr/contracts/package.py` | `KnowledgePackageManifest` and `BookReviewSummary` |
| `src/book_ocr/contracts/scan_condition.py` | `ScanCondition`, written by the projection |

The quick-start and the merge republish into the same work directory, so they pass its earlier
`knowledge.zip` as `BOOK_HISTORY` when one exists.

Tests: `tests/knowledge_package/test_history.py` (continuing, restoring, and resetting a history,
typed references, case collisions, concurrent builds), `test_exact_bytes.py` (CRLF conventions give
the same package bytes), `tests/contracts/test_keys.py` (the kinds, their vectors, and the published
registry manifest), `tests/knowledge_package/test_package.py` (manifest, schemas, the class on
every member, evidence opening in the package corpus, markers against the summary, records equal to
the run's own), `tests/knowledge_package/test_publication.py` (republication in both forms, an
interrupted publication, a killed and resumed run, refusals, the reader's refusals, the commands),
and `tests/testing/test_consumer_fixtures.py` (the fixture read through public names only, with no
host path in any member), and `tests/knowledge_package/test_seams.py` (every evidence and citation
anchor opens in a vault from the same run, a resolved decision publishes a new package, a run
export rebuild leaves the package alone, and a member dropped from its own manifest is refused;
[audit record](https://github.com/volod/book-ocr/blob/v2.0.0/docs/impl/records/0057-kn-event-horizon-integration-stage-3-implementation-audit.md)).

## Evidence

On 2026-12-02, on the RTX PRO 3000 Blackwell laptop host (Intel Core Ultra 7 265HX, CPython
3.12.3), the planted fixture package held 25 members: 5 documents with their sidecars, 21
accepted concepts, 8 relationships, 8 proposals, a 41-node and 39-edge graph, 12 mappings to
two planted schemes, and 3 unresolved markers that the summary counts per page. A synthetic book
that was killed mid-run and resumed packaged the same members, byte for byte, as one that ran
through, apart from the run id and capture time in the metadata sidecars and the manifest.

The same day, the six frozen-pilot pages of the 1,067-page handbook scan that the Stage 2 check
recovered with MinerU Standard on the GPU (PDF 18, 131, 258, 768, 963, and 1006) packaged as 33
members in 1.05 s with a 132 MB peak: 7 documents, 42 concepts, 5 relationships, 16 proposals, a
55-node and 15-edge graph, no queue entry, and no marker. The ZIP was 621 KB. Packaging it
again reported `unchanged`, the directory form had the same package SHA-256, and both verified.
The manifest records 6 of 1,067 pages.

On 2026-12-22, on the Intel Core 5 210H host, the 1,050-page merged handbook run packaged as 3,318
members in about 3 min with a 0.9 GB peak: 827 documents, 1,491 concepts, 233 relationships, no queue
entry, and an 86 MB ZIP that verifies in 6 s. Two first publications and one that continued their
history had the same package SHA-256. A republication whose package SHA-256 moves without a change
to the run, the options, or the history would overturn the determinism result.

[Package record](https://github.com/volod/book-ocr/blob/v2.0.0/docs/impl/records/0054-kn-event-horizon-integration-book-kn-knowledge-package.md),
[3.0.0 release record](../../records/0092-shared-key-scheme-shared-key-release.md),
[3.1.0 release record](../../records/0093-adhoc-release-3-1-0.md)
