# Changes since 1.0.0rc1 (unreleased)

The changes on `main` after the release candidate that a consumer must re-check. The final
release's notes are drawn from this page, and the owner chooses its version
([plan](../impl/plan.md#book-ocr-release-finalization)).

## Ontology record contracts and knowledge package 2.0.0

The ontology, term candidates, taxonomy mappings, knowledge graph, and corpus graph now use
`kn-ontology.*` contracts. Change Python imports for these five models from
`book_ocr.contracts` to the corresponding modules under `book_ocr.knowledge.core.contracts`
until the separate library is adopted. The top-level catalog dispatches the records by schema ID.

Evidence keeps the document ID, character range, role, and method. Page and note coordinates
move into `locators` tagged `page` and `note`. Each concept's index source carries the printed
page locators. Consumers can regenerate older exports and republish packages from their runs.

The manifest is now schema `2.0.0`. It names the ontology, mappings, and graph at their new IDs
and digests and records the staging library's `kn_ontology_version` as `0.1.0`. KN's staged
reader must update its package pin and member models for the final release.
[Record 0069](../impl/records/0069-kn-ontology-extraction-kn-ontology-record-contracts.md)

| Previous contract | Previous schema SHA-256 | Current contract | Current schema SHA-256 |
| --- | --- | --- | --- |
| `book-ocr.ontology` 1.1.0 | `bb038d93e19511b41fd679547052dadb792c0f4ae5f3747ed52ce67ec3ed1115` | `kn-ontology.ontology` 1.0.0 | `a02ed94f5c55368e74b818d4e199e34b02951ecb13a687af789e4115999c31ba` |
| `book-ocr.term-candidates` 1.0.0 | `32b5a885701c5dd87b158c5a1a082596e7ada6fb8554278b76bab18972abc95c` | `kn-ontology.term-candidates` 1.0.0 | `56a6ba817e94036321bbe922efac1deb6566eeb478bd47ae20b703697261b4c3` |
| `book-ocr.taxonomy-mappings` 1.0.0 | `16680091305699e95dfa8c7816adbe98e0f97833b84898f1972b6edff92e122d` | `kn-ontology.taxonomy-mappings` 1.0.0 | `dc08e362744f488f580d433f2b8b056f37ec48c7055a4988ac7b5968fc1f718b` |
| `book-ocr.knowledge-graph` 1.1.0 | `911e985250673987a69a7f03c753e6e7cd819f59f5b67b334b630e06193e0705` | `kn-ontology.knowledge-graph` 1.0.0 | `2eb4db2bd07825c5f0c0fe9bf2886aefbccfa74ef0ffb2cf1dc5a8524f5a5c19` |
| `book-ocr.corpus-graph` 1.0.0 | `4dd7499df9bf1ba5ce26c183639d921fdd146c3f6556e166caad24dfde071488` | `kn-ontology.corpus-graph` 1.0.0 | `05d24a75717e57cd918a8513b14859d6e0904e041350b1a6d9fdf5882cb49381` |
| `book-ocr.knowledge-package` 1.1.0 | `8ec188117749b363e584ff83f40d0acf14af10ec67f66d85518a0239b89d22c9` | `book-ocr.knowledge-package` 2.0.0 | `b707afb6c51e4cd6033e44ed0cc0d5533b43dafd97686fa5f681d8a73bb14771` |

## Knowledge package schema 1.1.0: the scan condition

The vault tells its reader which pages the scan holds twice, which printed pages and chapters it
lacks, and which pages are out of order or in poor condition. The corpus projection and the
knowledge package now carry the same findings as one record, so a consumer can count a repeated
page's text once and report a citation of a missing printed page as "not in the scan"
([record 0061](../impl/records/0061-kn-event-horizon-integration-book-package-scan-defects.md)).

- The projection writes `scan-condition-<source-sha256>.json` beside its documents, one per source,
  so books projected into one directory keep their own: one `book-ocr.scan-condition` 1.0.0 record
  (`book_ocr.contracts.scan_condition.ScanCondition`) with the declared class as `licence`.
  Ingestion that discovers documents by `.md` or `.txt` skips it
  ([fields](../impl/current/book-recovery/corpus-projection.md#scan-condition)).
- Package schema `1.1.0` added exactly one
  `corpus/scan-condition-<source-sha256>.json`, role `scan-condition`, named for the manifest's
  source, and its manifest lists the new contract. `read_package` refuses a package without it or
  with another, and a record whose source digest or page count differs from the manifest's or that
  names a page past it.
- The projection keeps what the scan holds: a repeated page's text is still in the corpus.
- `book_ocr.testing.scan_condition_pages` is a sixteen-page planted book whose scan repeats five
  pages and lacks three printed pages with a contents chapter inside them, and its package.
- In the vault, a one-page gap is worded `p. 12` rather than `pp. 12`, and a Pages row for a gap
  lists only the chapters inside that gap.

| Contract | Version | Schema SHA-256 |
| --- | --- | --- |
| `book-ocr.knowledge-package` | 1.1.0 | `8ec188117749b363e584ff83f40d0acf14af10ec67f66d85518a0239b89d22c9` |
| `book-ocr.scan-condition` | 1.0.0 (new) | `d2439cfa1a66c88790db29cea218c276d9ce5edd2940068f132d9a689d751abc` |

The other digest changes since the [candidate](1.0.0rc1.md#contracts-a-consumer-pins) are
listed in the ontology contracts and index locators sections of these notes. KN Event
Horizon's reader pins package version `1.0.0` and the candidate's digests, so its consumer check
reopens with its plan task `book-package-scan-condition`.

## Block ids Obsidian indexes

In Obsidian a page link, an index locator, or a concept's evidence link now opens its page.
Before, it opened the end of the previous page. Every figure, table, section, and equation
anchor is now in Obsidian's block index
([record 0065](../impl/records/0065-scanned-book-recovery-book-vault-block-anchors.md)).

- A page anchor `^pNNNN` sits on an empty `<div></div>` carrier written just before the page's
  first block. A numbered item's anchor that would share a block with another id gets a carrier
  too. Anchor names are unchanged, so every link, the projection's anchor citations, and the
  package read the same names. Only the note text around them changed.
- `book-ocr validate` fails a vault where an anchor would be lost or filed on the wrong block
  (`unindexed-block-anchor`). A vault rendered before this change fails it, so render again.

## Index locators open the cited passage

A concept note's index locator now opens the page the index cites in the vault, beside its PDF
page, and a printed page links wherever exactly one page of the scan carries it, read or fitted
([record 0066](../impl/records/0066-pdf-source-ontology-book-concept-locator-navigation.md)).

- A folio the structure fitted between read neighbours (status `gap`) now resolves in the vault,
  the projection, and the ontology, and says so: `fitted: true` on the projection's `IndexPage`
  and resolved page `PrintedCitation`, on the ontology's `IndexLocator`, and `folio fitted` on
  the concept note. Before, every such citation was an unresolved mapping gap.
- A printed page that one page of the scan carries links even when the structure lists it as an
  ambiguous folio because a stray numeral elsewhere also claimed it. A printed page the scan
  holds twice or lacks stays unresolved, as before; the concept note words it as the scan
  condition does (`the scan holds p. N twice`, with a link to each copy, or `not in the scan`).
- A page split across notes links the note where its printed text opens (`^pNNNN-note-N`), not
  an earlier note that holds only its running header and folio. Vault page links, printed page
  citations, and index locators all change with it; anchor names do not. When a paragraph that
  runs onto a page is cut at the section cap, the projection and the concept note take the first
  note whose projected text holds the page; before, such a page was unmapped.
- `book-ocr.references`, `book-ocr.ontology`, and `book-ocr.knowledge-graph` (which embeds the
  ontology's concepts) gained the `fitted` field in schema `1.1.0`. That revision carried
  more resolved locators and citations than the same run's `1.0.0` records. The table below
  gives the digests at that revision.

| Contract | Version | Schema SHA-256 |
| --- | --- | --- |
| `book-ocr.references` | 1.1.0 | `6bec78fa6632267bc4f25e5ffa17dc40721ebeded812777e8e5b37d68f6dc96a` |
| `book-ocr.ontology` | 1.1.0 | `bb038d93e19511b41fd679547052dadb792c0f4ae5f3747ed52ce67ec3ed1115` |
| `book-ocr.knowledge-graph` | 1.1.0 | `911e985250673987a69a7f03c753e6e7cd819f59f5b67b334b630e06193e0705` |

## Index entries keep their printed heading

An index sub-entry and its pages now stay with the heading the book prints them under
([record 0067](../impl/records/0067-pdf-source-ontology-book-index-entry-attribution.md)). No
contract changed, but a real book's ontology, knowledge graph, and concept notes change with it.

- An entry printed over several lines is one entry. A word broken by a hyphen is read whole
  (`Attitude Determination and Control System (ADCS)`), an acronym or pages on the next line
  finish the line before, and a see clause may run over three lines.
- In an index read without indent, a capitalized line that the alphabetical run drops is still a
  heading when it shares its first word with the heading beside it, or when it prints no pages,
  opens sub-entries, and opens with that heading's letter. A letter heading (`## D`) ends the
  heading before it. A heading cut off mid-line or too long to be a label still holds its
  sub-entries.
- On the target scan the ontology goes from 1,382 to 1,463 concepts, and 105 headings change
  their locators. Eleven concepts take the full printed heading as their key
  (`Compton Gamma Ray Observatory` becomes `Compton Gamma Ray Observatory (CGRO)`), so their ids
  change. One becomes the alias its see line prints, and three, whose only locators belonged to
  other headings, are gone. No other concept's id changes.

## Corpus documents and node ids

The note boundaries of
[record 0059](../impl/records/0059-scanned-book-recovery-book-note-boundary-continuity.md) and
the chapter headings of
[record 0060](../impl/records/0060-scanned-book-recovery-book-chapter-heading-recovery.md) change
which documents a real book projects into and the hierarchy node ids behind their logical keys.
No contract changed for them, but a real book's package changes with them, so the consumers'
checks run again on the final build.

## Package layout: recovery and knowledge domains

The library is regrouped into two domains, so module import paths below `book_ocr` changed, and
no old path is kept as an alias. No record, contract, schema, or option changed, one legacy command
form was removed, and no run output changed: stage keys name no module, so an existing run resumes
and reuses its stages.

- Unchanged import paths: `book_ocr.project_info`, `book_ocr.cli` (`book_app`,
  `cli.context.set_stage_registry`), every `book_ocr.contracts` module, every `book_ocr.testing`
  fixture, and `book_ocr.support` (`paths.resolve_data_dir`, `gpu.GpuRequirementError`). Any
  other import of the candidate fails on this build, so each consumer lists its imports and
  command forms against these notes when it re-pins
  ([plan](../impl/plan.md#book-ocr-release-finalization)).
- The knowledge package writer and reader moved from `book_ocr.package` to
  `book_ocr.knowledge_package` (`write_package`, `read_package`, `verify_package`), named for its
  contract `book-ocr.knowledge-package`. The `book-ocr package` command is unchanged.
- Recovery moved under `book_ocr.recovery`: the runner (`check_request`, `start_run`,
  `resume_run`) is `book_ocr.recovery.pipeline.runner`; the review queue is
  `book_ocr.recovery.review` (`build`, `io`, `decide`, `constants`); structure is
  `book_ocr.recovery.document.structure.build`; the vault is `book_ocr.recovery.publication.vault`;
  its check is `book_ocr.recovery.publication.validate.check`; the projection is
  `book_ocr.recovery.publication.projection.build`.
- Ontology and graphs moved to `book_ocr.knowledge`, which exports the same entry points the old
  `book_ocr.ontology` package did; the cross-book vault is `book_ocr.knowledge.corpus.build` and
  its check `book_ocr.knowledge.corpus.validate`.
- Inside `book_ocr.knowledge`, the source-agnostic modules (claims and their acceptance,
  candidate patterns, scheme loading and matching, the term graph and SKOS, cross-source grouping,
  the ontology vault notes and profiles, and the lexicon checks) moved into
  `book_ocr.knowledge.core`, the staging copy of the kn-ontology library
  ([record 0068](../impl/records/0068-kn-ontology-extraction-kn-ontology-core-isolation.md)). The
  names `book_ocr.knowledge` exports, `corpus.build`, and `corpus.validate` are unchanged, and
  `book_ocr.knowledge` now also exports the entry points recovery uses.
- The command list of `book-ocr --help` is in workflow order: recovery, evaluation, publication,
  knowledge, then `info`.
- `book-ocr review-queue <run-dir>` is gone; the queue is built with
  `book-ocr review-queue build <run-dir>`, as `make book-ocr-review-queue` now does. A mounted
  `llb book-ocr review-queue <run-dir>` fails the same way.

Every moved entry point is in the
[library interface](../impl/current/book-recovery/library-interface.md#python-api).
