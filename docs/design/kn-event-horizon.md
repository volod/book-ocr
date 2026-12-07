# KN Event Horizon Integration

This page is the design detail behind
[Stage 3 KN Event Horizon integration](spec.md#stage-3-kn-event-horizon-integration). It records
the contract between the two projects, how their plans depend on each other, and the KN Event
Horizon tasks the integration relies on. The book-ocr tasks are in the
[plan](../impl/plan.md) under `pdf-source-ontology` and `kn-event-horizon-integration`.

The KN design was read from the
[KN Event Horizon specification](https://github.com/volod/kn-event-horizon/blob/main/docs/design/spec.md)
on its `main` branch as of 2026-11-29: its knowledge integrity rules, ontology and taxonomy,
evidence model, source management, ingestion engine, and Obsidian export. It was read again on
2026-12-02 from the `kn-13-bo-integration` branch, where KN gained the `book-sources`
capability.

## How KN uses a recovered book

KN aggregates domain knowledge, first for `space`, under an ontology and taxonomy held as
reviewed seed data. It keeps claim-level provenance and rights. A reference book such as the
target handbook supplies documents, terminology, and source statements. It is evidence to cite,
not an authority that writes facts. KN's ingestion prefers structured sources and treats
document extraction last. A recovered book therefore arrives as one owner-supplied package with a
checksum, a package profile, and a reviewed source configuration. KN's staged import,
`kn book import`, verifies and classifies it and is the consumer check book-ocr's Stage 3
evaluation relies on; carrying it through KN's prefetched-dataset method into the raw archive
and evidence store is KN's own later work. KN never runs recovery inside its ingestion engine.
KN's AI extraction lane may later propose claims from permitted package text, under its own
review and its own gates.

## Package contract

| Package member | book-ocr source | KN target | Rule |
| --- | --- | --- | --- |
| `manifest.json` | Package writer (`book-ocr.knowledge-package`) | Snapshot identity and package profile | Package schema and version, book-ocr and kn-ontology versions, contract schema digests, source SHA-256 and page count, redistribution class, language, run id, capture time, projection options, member paths, roles, SHA-256s, and sizes |
| `corpus/*.md` and sidecars | [Corpus projection](../impl/current/book-recovery/corpus-projection.md) | `document` entities and evidence | Locator = PDF page plus character span from the citation sidecar; origin `urn:sha256:<source>`; fetch time = capture time; parser identity = book-ocr version; contract identity = schema digest; markers stay unusable as evidence |
| `ontology/ontology.json` | [Source ontology](../impl/current/book-recovery/source-ontology.md) record (`kn-ontology.ontology`) | Concept scheme proposal | Origin `native`, state `unverified`; KN's reviewed import classifies every row; carries the class as `licence` |
| `ontology/book.ttl` | SKOS export | Interchange copy of the same scheme, checked against the records | `ConceptScheme` with the class as `dcterms:accessRights`; one `skos:Concept` per ontology concept and per typed term of the graph (`entity:<hash>`); `prefLabel` with language, `altLabel`, `definition` (printed text), `broader` and `narrower`, `notation` |
| `ontology/mappings.json` | Taxonomy alignment proposals (`kn-ontology.taxonomy-mappings`) | Concept mapping candidates | SKOS mapping type, method, score, and evidence; never accepted on import; empty, never absent, when no reference scheme is aligned |
| `ontology/graph.json` | Knowledge-graph record (`kn-ontology.knowledge-graph`) | Relation assertion candidates | Only `asserted` edges become reported assertions awaiting review; `structural`, `mention`, and `mapped` edges are navigation |
| `review/summary.json` | Queue and markers (`book-ocr.review-summary`) | Import quality results | Open markers and queue size per page; a large open count is a quality result, never a silent drop |
| `corpus/scan-condition-<source-sha256>.json` | [Scan condition](../impl/current/book-recovery/corpus-projection.md#scan-condition) (`book-ocr.scan-condition`) | Evidence independence and import quality results | A repeated page's evidence names its first copy and is not counted as independent support; each run of printed pages the scan lacks, with the contents chapters inside it, is reported as missing; every other row is a per-page quality result. Exactly one per package, named for the manifest's source; a record naming a page past the manifest's page count refuses the package |

The [kn-ontology extraction](kn-ontology.md#contracts) moves the ontology, mapping, and graph
records to the `kn-ontology` namespace. The current package schema is `2.0.0`. KN updates its
pinned names and digests at the final release tag.

The package bytes are deterministic: sorted members, canonical JSON, and a ZIP whose entries
are stored uncompressed with fixed timestamps and modes, since deflate output varies across
zlib builds. Republishing the same inputs, including after resume, gives the same package
SHA-256, so KN's import of an unchanged package is `not_modified`. The ZIP holds no link, no
directory entry, and no absolute or parent path, and `book-ocr validate-package` refuses a
package that does, the same rules KN's unpacking applies. The fixed member set lets KN's package
profile list the expected files; the scan condition's path follows from the manifest's source
SHA-256.

## Rights, verification, language, identity

- **Rights.** `local-only` maps to KN's most restrictive class. Nothing from the package reaches
  dashboards, KN's Obsidian export, or interchange packages unless the owner opts in.
  `redistributable` is the operator's declaration. KN still applies its own rights review and
  maintainer approval before the source is enabled. The book is never committed to either
  repository.
- **Verification.** A book-ocr queue decision or pilot acceptance is a transcription decision
  about the scan. Under KN rule 14 it must not become `human_verified_at` for a fact. A KN
  reviewer can verify a claim that cites the book through KN's own decision log.
- **Language.** Book text keeps its original language. book-ocr does not translate. KN's
  Ukrainian labels come from KN's reviewed translation process and fall back to the English
  original as KN's localization rules state.
- **Identity.** A book concept id is a stable function of the source checksum and the concept
  key. KN mints its own ids and records the book id as a source-qualified identifier. A concept
  is never merged with a KN entity by label alone. Matching stays a scored, reviewable KN
  decision.
- **Untrusted content.** Package text is data. It cannot instruct KN's runtime, its inference
  service, or a coding agent.

## Reference schemes in the other direction

[Book-ocr taxonomy alignment](../impl/current/book-recovery/source-ontology.md#reference-taxonomy-alignment)
reads KN's reviewed schemes as reference input through
`kn vocabulary export --format skos --scheme <id>`, for example the ESA Generic Product Tree,
the ESA Technology Tree, and the NASA Technology Taxonomy. The scheme's KN verification state
travels with it. book-ocr tests use a synthetic Turtle file of the same shape. Neither CI reads
the other's checkout, and no KN scheme content is committed to book-ocr.

## Mutual dependencies

Each plan's `Requires` field names only that repository's own open tasks, because each
integrity checker knows only its own plan. A prerequisite in the other repository goes in the
task's `Dependencies` field as repository plus task id or release tag. A change to the package
schema version reopens the consumer acceptance on both sides.

KN registers the import as its own capability, `book-sources`, with the
[book-ocr integration design](https://github.com/volod/kn-event-horizon/blob/main/docs/design/integrations/book-ocr.md)
on its side. The verification, locators, classification, and rights that this page proposed as
`book-package-source`, `book-scheme-proposal-import`, and `book-evidence-locators` are available
in KN as a staged import, `kn book import`, which writes nothing to KN's database. The engine
path through KN's prefetched-dataset method and the export-time exclusion are KN plan tasks.

```text
book-ocr                                   KN Event Horizon
book-kn-knowledge-package (shipped) -> package schema + book_ocr.testing fixture
book-ocr-release-candidate (v1.0.0rc1) -> dev pin in KN uv.lock (available)
                                           kn book import, staged (available)
                                           prefetched-dataset-method (open)
                                             -> book-package-archive-load
                                             -> book-export-exclusion
book-kn-consumer-acceptance (accepted)  <- KN revision 1ab0e55: the pin and the staged import
                                           (the engine path and export checks stay KN tasks)
book-ocr-release-finalization            -> book-ocr-release-repin
  (final tag, then both consumers' re-pin)
book-package-scan-defects (accepted)    -> book-package-scan-condition (schema 2.0.0)
```

### KN tasks this integration relies on

| KN task | Lane | Requires (KN) | Dependencies (book-ocr) | Acceptance |
| --- | --- | --- | --- | --- |
| staged import (KN record 0064, revision `1ab0e55`) | available | none | `v1.0.0rc1` fixture and schema digests | The fixture imports with page-and-span evidence for every document, every row classified with a reason, `local-only` without an export audience, `not_modified` on repetition; hostile, drifted, and wider-rights packages refused |
| `book-package-archive-load` | agent | `ingestion-engine-implementation-audit` | the package contract | `kn source run` archives the package as a blob snapshot, writes the evidence, and replays to the same keys |
| `book-export-exclusion` | agent | `book-package-archive-load` | the declared class | No `local-only` row in any KN export |
| `book-ocr-release-repin` | agent | none | the final tag | The final release's digests and fixture pass KN's book tests |
| `book-package-scan-condition` | agent | `book-package-archive-load` | package schema `2.0.0` and `book_ocr.testing.scan_condition_pages` at the final tag | Each repeated page's evidence names its first copy and is not counted twice; the report names the gap's printed range and its contents chapter; a record naming a page past the manifest's page count refuses the package |
| `approve-book-source` | human | none | none | The owner's rights review enables a real book |
| `book-obsidian-references`, `book-concept-identity-matching`, `book-claim-extraction` | agent, optional | the KN audits they name | the vault anchors and permitted text | Explicit vault references, scored matches, and reviewed claim candidates |

## What would change this design

A KN decision to run recovery in-process would replace the package with the mounted
`book_app` and the Stage 2 parity checks. A KN contract that cannot hold a page-and-span locator
would block evidence import and must be resolved in KN's evidence model first. A book-ocr export
contract change is a consumer-visible interface change and goes through the specification
first.
