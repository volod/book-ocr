# kn-ontology Library Extraction

This page is the design detail behind
[Stage 4 kn-ontology library extraction](spec.md#stage-4-kn-ontology-library-extraction). It records
why the source-agnostic half of the knowledge domain moves into a separate library, `kn-ontology`,
what moves and what stays, the port between them, the contracts, how the library reaches the
consumers, and which other repositories it would serve. The
[Stage 4 audit record](../impl/records/0073-kn-ontology-extraction-stage-4-implementation-audit.md)
maps the extraction to its verification. The final release and consumer checks are in the
[release record](../impl/records/0074-kn-event-horizon-integration-book-ocr-release-finalization.md).

## Decision

Extract. The knowledge domain already behaves as two parts: a source-grounded ontology and
graph engine, and the book adapters that feed it. A separate library makes the evidence boundary
the specification already promises ("the knowledge domain reads that projection as its evidence
boundary") a real one. It also gives KN Event Horizon and loc-lm-bench one shared, typed
definition of the records and vocabularies they now re-derive. The extraction is narrower than
`src/book_ocr/knowledge/`: the book's apparatus readers, its evidence source, the recognition
bridge into review, the corpus of nested book vaults, and the knowledge package stay in book-ocr.

The owner chose to land the extraction before the final 1.0.0 tag, so KN and loc-lm-bench re-pin
once, to a release that already depends on kn-ontology.

## Evidence

The measurements below were read from this repository at commit `5422af5`, from local checkouts
of KN Event Horizon (`5872b57`) and loc-lm-bench (`69d4498a`), and from the public GitHub pages of
the other repositories named below, on 2026-12-06. A later refactor that moves the counts
substantially, or a consumer decision to stop reading these records, would overturn the
assessment.

- **Size and coupling.** `knowledge/` holds 58 modules and 6,369 lines. 25 modules import
  recovery internals rather than published contracts: vault constants and names, the citation
  grammar and index segmentation, folio page labels, projection locations, validation types, the
  review lock, and the OCR confusion classes. In the other direction, recovery imports knowledge
  in 8 places: the vault render, vault validation, and the review queue's advisory flags.
- **Source-agnostic share.** About 4,400 of those lines are not specific to the book once a port
  replaces their recovery imports: claim acceptance, scheme loading and mapping proposals, the
  term subgraph and SKOS export, cross-source grouping, the Obsidian profiles and their
  validation, term-candidate patterns, and the lexicon checks. The five record contracts of the
  ontology family hold another 541 lines.
- **KN Event Horizon.** `kn.semantic` (about 2,000 lines) holds KN's own SKOS export, seed
  ontologies, verification states, and label normalization. `kn.books` re-parses book-ocr's
  ontology, mapping, and graph records with rdflib (`schemes.py`, 267 lines) and pins their
  schema digests by name, because KN never imports book-ocr at runtime. The two repositories
  share one hidden contract: book-ocr's scheme loader matches KN's verification predicate by the
  string suffix `#semantic/verificationState`. KN's `obsidian-export`, `ontology-taxonomy`, and
  `data-contracts` capabilities are still planned.
- **loc-lm-bench.** `llb.prep.ontology` (about 10,000 lines) induces an ontology with a model to
  draft gold items. Every artifact carries a `SourceSpan` of document id, character offsets, and
  exact text, the same evidence shape as book-ocr's evidence span. `llb.graph` keeps a GraphRAG
  graph whose mentions carry the same span. loc-lm-bench mounts `book_ocr.cli.book_app`, so it
  installs book-ocr and everything book-ocr depends on.
- **Transitive install.** A test run with uv 0.13.7 in a scratch directory used three local git
  repositories. A library named its dependency as a PEP 508 git reference to a tag, and a consumer
  pinned that library as a uv git source. The consumer's lock resolved the dependency with no
  configuration of its own. When the consumer also pinned the dependency directly at the same tag,
  it still resolved. At another tag, resolution failed. `[tool.uv.sources]` alone would not work
  here, because a dependency's sources are not part of its published metadata.

## What moves and what stays

| Part | Moves to `kn_ontology` | Stays in `book_ocr` |
| --- | --- | --- |
| Ontology | claim model, alias and relationship acceptance, statement patterns, concept keys and stable ids (`ontology/aliases`, `assemble`, `book`, `claims`, `relations`, `statements`, `terms`) | the book's evidence source and run publication (`ontology/source`, `build`) |
| Apparatus | none | glossary and index readers, which depend on the citation grammar and printed-page mapping |
| Candidates | heading, nomenclature, and definition patterns, extraction, type filter (`candidates/patterns`, `extract`, `config`) | publication over a run (`candidates/build`) |
| Taxonomy | SKOS and CSV scheme loading with verification state, lexical matching, decision records (`taxonomy/input`, `match`, `terms`, `decisions`, alignment from `build`) | the run's review store and lock, supplied to the library |
| Graph | term subgraph and deterministic Turtle (`graph/native`, `skos`, `terms`) | structure and printed cross-reference edges, run publication (`graph/structure`, `build`) |
| Corpus | grouping through accepted mappings or review decisions (`corpus/graph`), wikilink scoping (`corpus/links`) | composing nested book vaults (`corpus/build`, `tree`, `notes`, `validate`) |
| Vault | metadata profiles, tags, concept and taxonomy notes, their validation (`vault/metadata`, `tags`, `profiles`, `notes`, `taxonomy`, `validate/*`) | printed-page locators and the bridge into the vault render (`vault/locators`, `publication`) |
| Recognition | lexicon near-miss and acronym and unit consistency checks, with the confusion classes injected (`recognition/lexicon`, `consistency`, `evidence`) | the bridge into the review queue (`recognition/check`) |
| Contracts | ontology, term candidates, taxonomy mappings, knowledge graph, corpus graph, the rights class, and the verification vocabulary | projection, references, structure, markers, scan condition, recognition review, knowledge package |

The knowledge package stays in book-ocr. It is one producer's delivery format, and KN pins it
by name and digest.

## The port

The library reads its evidence through three protocols that a producer implements. Nothing
crosses the port as a book-ocr type.

- **Evidence source.** It provides the documents (id, text, language, and rights class) and the
  spans that are not evidence (book-ocr's unresolved-reading markers). It maps a character span
  to its locators: a source page and region where the producer has them, and the note and block
  anchor that a reader opens.
- **Vault conventions.** These are the slug function, the home note, block-anchor names, and the
  section size caps that the rendered notes share with the producer's own vault.
- **Review store.** This is where mapping and lexicon verdicts persist, and the lock that
  serializes them. The producer owns the path. In book-ocr it stays the run's review directory.

book-ocr implements the three protocols over its projection, vault, and review queue. An
in-memory implementation over synthetic Markdown documents is `kn_ontology.testing`, so the
library's own tests need no recovery run.

## Contracts

The ontology family moves to the `kn-ontology` namespace, one family per record:
`kn-ontology.ontology`, `kn-ontology.term-candidates`, `kn-ontology.taxonomy-mappings`,
`kn-ontology.knowledge-graph`, and `kn-ontology.corpus-graph`.

- **Evidence span.** The span core is required: document id, character range, role, and method.
  The span can also carry a closed, versioned set of locators: `page` (a page number and a
  producer block id) and `note` (a vault file and an anchor). A new locator kind is a minor
  version of kn-ontology. A producer can give the core with no locator at all.
- **Book-specific fields.** An index locator's printed page and whether it was fitted are
  book-specific. They stay in the ontology record as the `index` source's locator. They do not
  become fields of every concept.
- **Rights and verification.** The rights class (`local-only`, `redistributable`) and the
  scheme verification states are defined once, in kn-ontology. book-ocr's projection imports the
  rights class, and the projection's schema bytes do not change. The SKOS predicate that carries a
  scheme's verification state is a named constant of the library's vocabulary, which KN can
  adopt in place of the string suffix.
- **Catalog.** kn-ontology publishes its own schema catalog and committed schemas. book-ocr's
  catalog includes them, so `read_current` still dispatches every record a run holds.
- **Knowledge package.** The package moves to schema `2.0.0`. Its manifest names the
  `kn-ontology.*` contract digests and the kn-ontology version. KN's pinned names and digests
  change once, at the final tag.

## Dependency and pinning

- book-ocr names kn-ontology in `project.dependencies` as a PEP 508 git reference:
  `kn-ontology @ git+https://github.com/volod/kn-ontology@<ref>`. A consumer that installs
  book-ocr from its tag gets kn-ontology without configuring it.
- The owner publishes the kn-ontology tag before book-ocr adopts it. book-ocr's lock records
  the commit resolved by that tag.
- A consumer that imports `kn_ontology` itself declares the same reference that book-ocr's
  release names. A different reference fails resolution, and that is the intended signal. KN,
  which never imports book-ocr at runtime, can import kn-ontology without importing its producer.
- Co-development uses [`make kn-ontology-editable`](../guide/development.md#setup)
  with `KN_ONTOLOGY_DIR` to install a checkout into `.venv` without changing `uv.lock`.
- kn-ontology needs Python 3.12 or newer. Its runtime dependencies are `pydantic`, `rdflib`,
  and `pyyaml`. It has no command of its own at extraction: the commands stay in `book-ocr`.

## The library's scope

The [standalone specification](https://github.com/volod/kn-ontology/blob/main/docs/design/spec.md)
defines the library's capabilities, their boundaries, and their evaluations.

- **Evidence-grounded ontology records.** A concept, alias, or relationship is accepted only
  when cited source text settles it. An ambiguous or ungrounded claim stays a proposal.
  Identifiers are stable functions of the source and the concept key.
- **Scheme interchange and verification.** Reference schemes load from SKOS Turtle or the CSV
  profile, pinned by checksum and carrying their verification state. The library exports its
  native scheme as deterministic Turtle.
- **Mapping proposals and review.** Mappings are SKOS mapping kinds with method, score, and
  evidence. No mapping is accepted without a recorded decision.
- **Knowledge graph.** Typed nodes and edges keep the `asserted`, `structural`, `mention`, and
  `mapped` kinds apart. No inferred edge is published as a source statement.
- **Cross-source grouping.** Sources are grouped only through accepted mappings or recorded
  decisions, never by label alone.
- **Markdown and Obsidian views.** The four metadata profiles are `core`, `tag-ontology`,
  `open-ontologies`, and `ontomark`, each with its mechanical validation. Rendering never changes
  the producer's content text, anchors, or file names.
- **Lexicon cross-check.** Advisory near-miss and consistency flags from a source's own lexicon
  feed a producer's review. They make no text edit.

The following are not in scope at extraction:

- general data-contract tooling, which is ss-common's ODCS layer;
- OWL reasoning, a taxonomy editor, a server, and any model call;
- book recovery.

Ordering knowledge for a linear artifact is a later kn-ontology capability. The idea is a reading
order that respects accepted `broader` and `part-of` relations and inserts links at first
mention. It goes through kn-ontology's own specification with its own evaluation and its own
negative result.

## Which repositories it serves

| Repository | Benefit | Basis | First step after the extraction |
| --- | --- | --- | --- |
| book-ocr | High | Producer. The coupling above becomes a typed port | This plan |
| kn-event-horizon | High | Typed reading of the book records it re-parses. One verification vocabulary instead of a string suffix. A base for its planned Obsidian export and SKOS scheme work. It imports a neutral library, not its producer | A KN plan task: read the package's `kn-ontology.*` members through the library's models, and adopt the verification constant |
| loc-lm-bench | Medium | Installs kn-ontology through book-ocr. Its GraphRAG graph and induced ontology carry the same span shape | An optional loc-lm-bench task to load a book's knowledge graph into the graph lane. Whether the induced ontology can be expressed as kn-ontology records is research with a valid negative result |
| fl-op | Low | Its optimization ontology and domain mapping are documentation pages, and its contracts are ODCS. It supports Python 3.10, and kn-ontology needs 3.12 | None until fl-op wants its vocabulary as a reviewable scheme |
| ss-video | Low | Normalizes phrases into a mission ontology, and builds a scene graph on an edge service | None now. A later need for vocabulary loading and label normalization would be a scheme consumer only |
| ss-common | Boundary, not a consumer | Owns ODCS v3 contracts for the ss services | Keep the two apart. Tagging an ODCS field with a scheme concept is a possible later kn-ontology question |
| ramble-session | None yet | A template-stage skeleton whose stated purpose, structuring tacit expertise, fits the library | Revisit when it holds content |
| ss-track, ss-fusion, ss-control, ss-sens, clml, kreditsicherungsrecht | None | No ontology, taxonomy, vocabulary, or knowledge-graph code or documents were found | None |

## Cross-repository order

```text
kn-ontology repository (owner creates from agent-py)
book-ocr: kn-ontology-core-isolation -> kn-ontology-record-contracts
        -> kn-ontology-library-extraction (owner publishes the kn-ontology tag)
        -> book-ocr-kn-ontology-adoption (book-ocr pins the published tag)
        -> book-ocr-release-finalization (owner tags book-ocr)
        -> KN book-ocr-release-repin, loc-lm-bench re-pin (package schema 2.0.0)
        -> integration tasks in KN and loc-lm-bench, planned in their own repositories
```

## What would change this design

The extraction stops and closes negative in either of two cases:

- the core cannot drop its book-ocr imports without a book-specific type in the library's public
  interface;
- the synthetic vaults cannot stay byte-identical across the move.

The isolated core inside book-ocr stays as the structural gain. A KN decision to keep re-parsing
the package without the library removes KN from the consumers, but not the book-ocr case. A
kn-ontology release published to a package index would replace the git reference and its
pinning rule.
