# Changes since 1.0.0rc1 (unreleased)

The changes on `main` after the release candidate that a consumer must re-check. The final
release's notes are drawn from this page, and the owner chooses its version
([plan](../impl/plan.md#book-ocr-release-finalization)).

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
- The knowledge package is at schema `1.1.0`. It holds exactly one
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

Every other contract digest of the [candidate's notes](1.0.0rc1.md#contracts-a-consumer-pins) is
unchanged. KN Event Horizon's reader pins package version `1.0.0` and the candidate's digests,
so its consumer check reopens with its plan task `book-package-scan-condition`.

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
  ([plan](../impl/plan.md#book-ocr-consumer-repin)).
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
- The command list of `book-ocr --help` is in workflow order: recovery, evaluation, publication,
  knowledge, then `info`.
- `book-ocr review-queue <run-dir>` is gone; the queue is built with
  `book-ocr review-queue build <run-dir>`, as `make book-ocr-review-queue` now does. A mounted
  `llb book-ocr review-queue <run-dir>` fails the same way.

Every moved entry point is in the
[library interface](../impl/current/book-recovery/library-interface.md#python-api).
