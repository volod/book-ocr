# 0068 -- kn-ontology-core-isolation

## Work contract

```markdown
#### kn-ontology-core-isolation

The knowledge domain cannot move as it stands. 25 of its 58 modules import recovery internals:
vault constants and names, the citation grammar, folio page labels, projection locations,
validation types, the review lock, and the OCR confusion classes. Recovery also imports knowledge
modules directly in 8 places. This task draws the line inside book-ocr first, so the move later
is a relocation, not a redesign.

1. Gather the modules that the [design's split](../design/kn-ontology.md#what-moves-and-what-stays)
   moves into one subpackage, `src/book_ocr/knowledge/core/`, grouped along the same seams
   (ontology, candidates, taxonomy, graph, corpus, vault, lexicon).
2. Replace each of their recovery imports with the [port](../design/kn-ontology.md#the-port).
   That is an evidence source, vault conventions, and a review store, defined as typed protocols
   in the core. The OCR confusion classes are injected.
3. Implement the three protocols in the book adapters that stay in `knowledge/`.
4. Route recovery's 8 call sites through the knowledge domain's public entry points.

- Serves: `kn-ontology-extraction` -- [Stage 4 kn-ontology library extraction](../design/spec.md#stage-4-kn-ontology-library-extraction)
- Agent status: CLEAR
- Dependencies: none. The contracts do not change here.
- User-visible outcome: Nothing changes for an operator or consumer. A maintainer can see the
  future library as one subpackage, and a test proves that it is self-contained.
- Scope boundary:
  - In scope: the module moves, the port protocols and their book implementations, the call
    sites, a layout test, and tests that move with their modules.
  - Out of scope: any contract, schema, record, or vault change, the new repository, and any new
    behavior.
  - The core may still import the five ontology-family contract modules and `contracts.base`,
    which the next task moves.
- Data and artifact paths: `src/book_ocr/knowledge/`, the recovery call sites under
  `src/book_ocr/recovery/publication/` and `src/book_ocr/recovery/review/`, `tests/knowledge/`,
  `tests/test_package_layout.py`, and a task record.
- Execution path:
  1. Capture the synthetic book's outputs (reading vault, four profile vaults, corpus vault,
     ontology, candidates, mappings, graph, Turtle, and knowledge package) from the pre-change
     tree with the `book_ocr.testing` fixtures.
  2. Move the modules and add the port.
  3. Extend the layout test, rerun the outputs, and run `make ci`.
- Acceptance gates:
  - The layout test fails if `book_ocr.knowledge.core` imports anything but the standard
    library, `pydantic`, `rdflib`, `yaml`, itself, `book_ocr.contracts.base`, or the five
    ontology-family contract modules. It is shown failing once with a recovery import planted.
  - Recovery imports the knowledge domain only through its public entry points.
  - Every captured output is byte-identical after the change, and the existing knowledge tests
    pass unchanged in what they assert.
  - Negative result: a recovery import that cannot leave the core without a book-specific type
    in a protocol is recorded in the task record with the reason. If no reworking removes it,
    the extraction stops as the specification states.
- Documentation target: [Source ontology](current/book-recovery/source-ontology.md) and the
  architecture note of [Book recovery](current/book-recovery.md).
```

## Implementation and decisions

The source-agnostic modules moved with `git mv` into `src/book_ocr/knowledge/core/`, grouped as
the [design's split](../../design/kn-ontology.md#what-moves-and-what-stays) groups them:

| Core subpackage | Modules | From |
| --- | --- | --- |
| `ontology` | `aliases`, `assemble`, `book`, `claims`, `relations`, `statements`, `terms`, and the new `documents` | `knowledge/ontology/`; `documents` holds `Fragment`, `SourceDoc`, and `DocRole` split out of `ontology/source.py` |
| `candidates` | `patterns`, `extract`, `config` | `knowledge/candidates/` |
| `taxonomy` | `input`, `match`, `terms`, `decisions`, and the new `align` | `knowledge/taxonomy/`; `align` is the proposal-and-verdict step of `build._align` |
| `graph` | `native`, `skos`, `terms` | `knowledge/graph/` |
| `corpus` | `graph` (grouping and `book_publication`), `links` | `knowledge/corpus/` |
| `vault` | `metadata`, `tags`, `profiles`, `notes`, `taxonomy`, `validate/` (`metadata`, `profiles`, `tags`, and the new `types`) | `knowledge/vault/` |
| `lexicon` | `labels`, `consistency`, `evidence` | `knowledge/recognition/` (`lexicon` became `labels`, so no module repeats its package) |

`core/port.py` defines the port as protocols, and `core/layout.py` names where the
ontology-family records sit. Each recovery import of the moved modules was replaced as follows:

| Former import | Replacement |
| --- | --- |
| `ontology.source.BookSource` in nine modules | `EvidenceSource` protocol (`source_sha256`, `docs`, `language()`); `BookSource` implements it and gains `language()` |
| `projection.language.detect_language` (native graph) | `EvidenceSource.language()`, which `BookSource` answers with `detect_language` over the same text |
| `contracts.markers.MARKER` in `claims`, `extract`, `lexicon/evidence`, `ontology/documents` | The document's own `markers` spans: `SourceDoc.unmarked` and `SourceDoc.masked` (used by `Span.masked`). `SourceDoc.resolved` dropped its token search, which its marker-span checks already cover |
| `contracts.markers.MARKER_PREFIX` in `terms.is_label` | Removed: `_MARKUP` already refuses every brace, so a token never reached the test |
| `contracts.markers.MARKER_PREFIX` in the gazetteer check | `CandidateConfig.unprintable`, a hook that refuses nothing in the core; book-ocr's `knowledge/candidates/config.py` subclass refuses a label holding a marker prefix, at the same point and with the same message. `book_ocr.knowledge.CandidateConfig` names the subclass |
| `contracts.markers.MARKER` in the proposals note | `VaultConventions.shown` |
| `vault.names.ascii_slug`, `vault.constants.TOC_FILENAME`, the copied `00_Table_of_Contents.md` | `VaultConventions.slug` and `home_note`; `BOOK_VAULT` in `knowledge/vault/conventions.py` |
| `folios.page_labels.PageLabels`, `PageMap`, `vault.locators.locator_place` (concept notes) | `PageLinks` protocol (`page_label`, `index_place`); `BookPageLinks` in `knowledge/vault/conventions.py` |
| `resolve.constants.REVIEW_DIRNAME`, `ontology.build.write_record` (mapping decisions) | `ReviewStore` protocol (`read`, `write`, `lock`); `RunReviewStore` in `knowledge/taxonomy/decisions.py`, which keeps `save_mapping_decision(run_dir, ...)` and `mapping_decisions_path` |
| `review.lock.review_lock` (alignment) | `RunReviewStore.lock()` |
| `evaluation...confusion.step_class` | `ConfusionClass`, injected through `RecognitionText`; `recognition/check.py` supplies the scorer's substitution class |
| `contracts.recognition_review.RecognitionFlag`, `FlagReason` | The core's `LexiconFlag` and `FlagReason`; `recognition/check.py` turns each flag into a `RecognitionFlag` before ordering, as before |
| `validate.types.VaultDoc`, `BookContext`, `Finding` | The core's `VaultNote` protocol (which `VaultDoc` satisfies), `RenderedVault`, and `Finding`; `knowledge/vault/findings.py` adapts `BookContext` and maps findings back |
| `validate.load.read_render_manifest` (corpus) | `book_publication(book, ontology, alignment, conventions, where)` in the core; `read_book_publication` moved to `knowledge/corpus/publication.py` |
| `apparatus.read.apparatus_claims` (assembly and extraction defaults) | Required `claims` arguments; the book adapters pass `apparatus_claims(source)` as the default did |
| `apparatus.glossary.list_items` (statements) | Moved with its pattern to `core/ontology/claims.py`; the apparatus readers import it from there |
| `ontology.build.ONTOLOGY_DIRNAME`, `taxonomy.build.MAPPINGS_RELATIVE`, `candidates.build.CANDIDATES_RELATIVE` | `core/layout.py` |

`write_record` moved to `book_ocr.support.fsutil`, beside `atomic_write_text`. It writes any
file atomically and leaves an unchanged file alone, so the review queue's recognition decisions
use it from there instead of importing the knowledge domain. That removes one of recovery's
eight knowledge imports. The other seven (the review build, the worksheet session, the taxonomy
advisory, the vault package and its render, and both validation modules) import only
`book_ocr.knowledge`, which now also exports `CONCEPTS_HUB`, `OntologyProfile`,
`current_alignment`, `local_wikis`, `mapping_decisions_path`, `ontology_findings`,
`recognition_cross_check`, `registered_inputs`, `save_mapping_decision`, `taxonomy_inputs_path`,
and `vault_ontology`. The vault package's lazy `OntologyProfile` export points at
`book_ocr.knowledge` too.

Decisions:

- The design lists block-anchor names and the section caps among the vault conventions. No
  moved module reads either: block anchors are checked by `corpus/validate.py`, and section caps
  are read by the run-publication adapters. Both stayed book-side, so the protocol does not
  declare them.
- The design's evidence source maps a span to its locators. Today's evidence span still carries
  `pdf_page`, `block_id`, `vault_file`, and `vault_anchor` as book-ocr's contract defines them, so
  `Fragment.cite` fills them as before. Turning them into the `page` and `note` locators is
  `kn-ontology-record-contracts`. Page labels and index places are a separate `PageLinks`
  protocol, because notes need them per book while the vault conventions are fixed per producer.
- `ReviewStore.lock` is used by the book's `align_taxonomy` only. The core's `save_decision`
  expects the caller to hold the lock, as `save_mapping_decision` did, because the run's lock is
  not reentrant.
- The lexicon's `FlagReason` repeats the five reasons of the recognition-review contract,
  because that contract stays in book-ocr. The adapter validates every flag through
  `RecognitionFlag`, so a reason the contract lacks fails loudly.
- Core names such as `BookPublication`, `BookTerms`, and `Book` were kept. They name no book-ocr
  type, and renaming the record contracts and their models is the next task.
- Two unit tests that exercise only core modules over a planted source moved with them:
  `tests/knowledge/taxonomy/test_match.py` became `tests/knowledge/core/taxonomy/test_match.py`,
  and `tests/knowledge/candidates/test_readers.py` became
  `tests/knowledge/core/candidates/test_readers.py`. The other knowledge tests run a recovery and
  stay as end-to-end tests.
- No negative result: every recovery import left the core without a book-specific type in a
  protocol. The protocols name only the standard library, `IndexLocator` from the ontology
  contract, and the core's own `SourceDoc`.

## Acceptance evidence

Status: accepted on 2026-12-06, on branch `ob-kn-13-extraction` from `9092b10`, with Python 3.12.16
and uv 0.13.7.

- **Byte-identical outputs.** A capture script ran the `book_ocr.testing` planted ontology book
  and its second edition (the corpus test's homonym variant) through structure. It made the
  recovery runs once and copied them to a fixed path for each capture, because a run directory
  name holds a timestamp and the render manifest records it. On a fresh copy it then built the
  review queue (with its recognition cross-check) and aligned both runs to the planted schemes
  with two accepted mappings each. It hashed every output: the review directories, the
  ontology, candidates, mappings, graph, and Turtle records, the reading vault, the four profile
  vaults, the second book's `ontomark` vault, the corpus vault of two books, and the knowledge
  package. The pre-change tree gave 533 outputs, identical across two captures. After the
  change, all 533 hashes are equal (`diff` empty). A mismatch in any vault, record, or package
  member would overturn this.
- **Layout test.** `tests/test_package_layout.py` gained three tests.
  `test_the_knowledge_core_is_self_contained` checks every import below `book_ocr.knowledge.core`,
  standard library and third-party included, against the allowed set.
  `test_the_core_check_refuses_a_planted_recovery_import` keeps the refusal pinned.
  `test_recovery_reads_knowledge_only_through_its_public_entry_points` refuses both an import of
  any `book_ocr.knowledge.*` module from recovery and a lazy-export string naming one. With
  `from book_ocr.recovery.review.lock import review_lock` planted in `core/port.py`, the core test
  failed with `Left contains one more item: 'book_ocr.knowledge.core.port ->
  book_ocr.recovery.review.lock'`. It passed again after the line was removed.
- **Existing tests.** The changes to tests are import paths, new call arguments
  (`apparatus_claims(source)`, `BOOK_VAULT`), the two moves above, and Ruff's line wrapping. No
  assertion changed.
- **`make ci`** passed: format, lint, mypy over 537 source files, complexity, shell lint,
  documentation links, spec-plan integrity, the contract drift check (no schema changed), and
  784 tests. `make lint-md` passed with 0 broken links.

## Handoff

- Next: `kn-ontology-record-contracts`, whose `Requires` entry for this task was removed. The core
  still imports the five ontology-family contract modules and `contracts.base`, as the scope
  allowed, and the evidence span still carries book-ocr's fields.
- Plan: 7 tasks before (5 agent, 2 human), 6 after (4 agent, 2 human). The capability
  `kn-ontology-extraction` stays planned. No registry or dependency change beyond the removed
  `Requires` entry.
- Current state: [Source ontology](../current/book-recovery/source-ontology.md#the-ontology-core-and-its-port),
  the architecture note of [Book recovery](../current/book-recovery.md), the
  [library interface](../current/book-recovery/library-interface.md) layout table, and the
  [unreleased changes](../../releases/unreleased.md#package-layout-recovery-and-knowledge-domains).
