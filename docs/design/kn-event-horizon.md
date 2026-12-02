# KN Event Horizon Integration

This page is the design detail behind
[Stage 3 KN Event Horizon integration](spec.md#stage-3-kn-event-horizon-integration). It records
the contract between the two projects, how their plans depend on each other, and the tasks the
KN Event Horizon owner is asked to add on that side. The book-ocr tasks are in the
[plan](../impl/plan.md) under `pdf-source-ontology` and `kn-event-horizon-integration`.

The KN design was read from the
[KN Event Horizon specification](https://github.com/volod/kn-event-horizon/blob/main/docs/design/spec.md)
on its `main` branch as of 2026-11-29: its knowledge integrity rules, ontology and taxonomy,
evidence model, source management, ingestion engine, and Obsidian export.

## How KN uses a recovered book

KN aggregates domain knowledge, first for `space`, under an ontology and taxonomy held as
reviewed seed data. It keeps claim-level provenance and rights. A reference book such as the
target handbook supplies documents, terminology, and source statements. It is evidence to cite,
not an authority that writes facts. KN's ingestion prefers structured sources and treats
document extraction last. A recovered book therefore arrives through KN's prefetched-dataset
method as one owner-supplied package with a checksum, a package profile, and a reviewed source
configuration. KN never runs recovery inside its ingestion engine. KN's AI extraction lane may
later propose claims from permitted package text, under its own review and its own gates.

## Package contract

| Package member | book-ocr source | KN target | Rule |
| --- | --- | --- | --- |
| `manifest.json` | Package writer (`book-ocr.knowledge-package`) | Snapshot identity and package profile | Package schema and version, book-ocr version, contract schema digests, source SHA-256 and page count, redistribution class, language, run id, capture time, projection options, member paths, roles, SHA-256s, and sizes |
| `corpus/*.md` and sidecars | [Corpus projection](../impl/current/book-recovery/corpus-projection.md) | `document` entities and evidence | Locator = PDF page plus character span from the citation sidecar; origin `urn:sha256:<source>`; fetch time = capture time; parser identity = book-ocr version; contract identity = schema digest; markers stay unusable as evidence |
| `ontology/ontology.json` | [Source ontology](../impl/current/book-recovery/source-ontology.md) record (`book-ocr.ontology`) | Concept scheme proposal | Origin `native`, state `unverified`; KN's reviewed import classifies every row; carries the class as `licence` |
| `ontology/book.ttl` | SKOS export | Interchange copy of the same scheme | `ConceptScheme` with the class as `dcterms:accessRights`, `prefLabel` with language, `altLabel`, `definition` (printed text), `broader` and `narrower`, `notation` |
| `ontology/mappings.json` | Taxonomy alignment proposals (`book-ocr.taxonomy-mappings`) | Concept mapping candidates | SKOS mapping type, method, score, and evidence; never accepted on import; empty, never absent, when no reference scheme is aligned |
| `ontology/graph.json` | Knowledge-graph record (`book-ocr.knowledge-graph`) | Relation assertion candidates | Only `asserted` edges become reported assertions awaiting review; `structural`, `mention`, and `mapped` edges are navigation |
| `review/summary.json` | Queue and markers (`book-ocr.review-summary`) | Import quality results | Open markers and queue size per page; a large open count is a quality result, never a silent drop |

The package bytes are deterministic: sorted members, canonical JSON, and a ZIP whose entries
are stored uncompressed with fixed timestamps and modes, since deflate output varies across
zlib builds. Republishing the same inputs, including after resume, gives the same package
SHA-256, so KN's import of an unchanged package is `not_modified`. The ZIP holds no link, no
directory entry, and no absolute or parent path, and `book-ocr validate-package` refuses a
package that does, the same rules KN's unpacking applies. The fixed member set lets KN's package
profile list the expected files.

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

```text
book-ocr                                   KN Event Horizon
book-source-ontology (shipped)
  -> book-term-candidates (shipped)
  -> book-reference-taxonomy-alignment (shipped) <- KN SKOS export (available)
  -> book-knowledge-graph-export (shipped)
  -> book-kn-knowledge-package (shipped) -> package schema + book_ocr.testing fixture
book-ocr-release-candidate (tag)        -> pin in KN uv.lock
book-ocr-release (final tag)            -> re-pin in KN uv.lock
                                           prefetched-dataset-method (open in KN)
                                             -> book-package-source       (proposed below)
                                             -> book-scheme-proposal-import (proposed below)
                                             -> book-evidence-locators    (proposed below)
book-kn-consumer-acceptance             <- KN revision with the three tasks above
```

### Tasks proposed for the KN Event Horizon plan

The KN owner adds these tasks in KN's own task shape and delivery groups. Each names the
book-ocr release it pins in `Dependencies`.

| Proposed KN task | KN capability | Requires (KN) | Dependencies (book-ocr) | Acceptance |
| --- | --- | --- | --- | --- |
| `book-package-source` | `ingestion-engine` | `prefetched-dataset-method` | A tagged book-ocr release with the knowledge package and its fixture | A `bulk_file` source with a package profile and rights block imports the fixture package; an unchanged package is `not_modified`; a member whose SHA-256 disagrees with the manifest is refused |
| `book-scheme-proposal-import` | `ontology-taxonomy` | `book-package-source` | The package's ontology and mapping members | Every proposed concept and mapping is classified `accepted`, `duplicate`, `needs_mapping`, or `rejected` with a reason; book schemes stay `native` and `unverified` |
| `book-evidence-locators` | `evidence-model` | `book-package-source` | The citation sidecar contract | Every document's evidence resolves to a PDF page and character span; a span over a marker is refused as evidence; `local-only` content is excluded from every export |
| `book-obsidian-references` (optional) | `obsidian-export` | `obsidian-export-core`, `book-evidence-locators` | The vault anchor in each citation row | A KN evidence note names the book page and vault anchor as an explicit reference, never a wikilink into another vault |
| `approve-book-source` | human lane, `source-management` | `book-package-source` | none | The owner records the rights review and enables the source |

## What would change this design

A KN decision to run recovery in-process would replace the package with the mounted
`book_app` and the Stage 2 parity checks. A KN contract that cannot hold a page-and-span locator
would block evidence import and must be resolved in KN's evidence model first. A book-ocr export
contract change is a consumer-visible interface change and goes through the specification
first.
