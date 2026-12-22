# 0091 -- adopt-kn-ontology-keys

## Work contract

The original plan task:

```markdown
#### adopt-kn-ontology-keys

Consumers cannot tell what kind of record a book-ocr document ID names. A document's predecessor is
inferred from files already on disk, so a restored text has no single correct `revision_of`, and an
inserted part can slide a positional ID onto unrelated text.

- Serves: `shared-key-scheme` -- [Shared key scheme](../design/spec.md#shared-key-scheme)
- Agent status: CLEAR
- Dependencies: The kn-ontology `v3.0.0` tag with its key scheme and migration tool, from
  kn-ontology's `key-scheme-core`, `key-scheme-families` and `key-scheme-release` tasks.
- User-visible outcome: Projected documents carry `book` document keys. Parts are keyed under a
  registered segmentation descriptor. File names and member paths are built from the keys, and
  publications form an explicit history named per part. Package references declare their accepted
  kinds. The knowledge package is schema `3.0.0`, with the kn-ontology `3.0.0` contract digests,
  the registry snapshot digest, the history member, and the segmentation descriptors. A migration
  tool reads the historical packages in its compatibility matrix and gives every document ID a
  status and, where it resolves, a verified key.
- Scope boundary:
  - the kn-ontology pin and book-ocr's registry extension (`bdoc`, `book`, `bpub`);
  - document identity in `recovery/publication/projection/identity.py`, with the segmentation
    descriptor and a named history as explicit inputs in place of directory inference;
  - exact UTF-8 LF bytes;
  - case-insensitive path checks;
  - writer-specific staging;
  - the export contracts and the knowledge package schema;
  - typed references and the migration tool;
  - `book_ocr.testing` fixtures.

  Integrity digests, block and structure node IDs, locators, run IDs and the ZIP container are
  unchanged. KN Event Horizon's re-pin is its own work.
- Data and artifact paths: `src/book_ocr/`, `src/book_ocr/testing/`, `schemas/`, `tests/`.
- Execution path: First add failing fixtures for every corner case in the specification section,
  including:
  - a corrected-then-restored text;
  - a first part inserted before existing parts;
  - front matter that shifts offsets, and supplementary characters in a span;
  - a projection with CRLF conventions;
  - two members that differ only by case;
  - packages at schema `2.0.0` (book-ocr `1.0.0`, kn-ontology `1.0.0`) and `2.1.0` (book-ocr
    `2.0.0`, kn-ontology `2.0.0`) for the migration tool.

  Then derive document keys through kn-ontology's key module and run `make generate-contracts`.
- Acceptance gates: G1 to G4 pass for `bdoc`, `book` and `bpub`, with reviewed positive and negative
  vectors. Every synthetic document ID validates as a `book` key, and every key reproduces from its
  recipe. A resumed run and a CRLF-convention run reproduce the same bytes and history. An inserted
  first part inherits no history. Every corner case has a passing test, and the package verifies at
  `3.0.0`. The migration tool gives every fixture document ID a status and, where resolved, a
  verified key, with no ambiguous entry resolved by choice. A saved mapping review keeps its verdict
  only through a verified binding. No product module derives a document identity outside
  kn-ontology's key module. `make ci` passes.
- Documentation target: [Knowledge package](current/book-recovery/knowledge-package.md) and
  [Corpus projection](current/book-recovery/corpus-projection.md).
```

The owner asked for it against the
[kn-ontology `v3.0.0` release](https://github.com/volod/kn-ontology/releases/tag/v3.0.0). This
record was opened after the first edits, not before them.

**Scope change by the owner, 2026-12-22, during the work.** "please do not support backward
compatibility datasets, we have not data from previous version", then "please support only version
3.0.0, remove absolete artifact from previous versions". The migration tool, its compatibility
matrix and crosswalks, the 2.x fixture packages, and the gates that name them are therefore out of
scope. The [specification](../../design/spec.md#shared-key-scheme) now states one version, and
`shared-key-release` no longer runs a migration. The other gates stand.

## Implementation and decisions

- **Keys.** `src/book_ocr/contracts/keys.py` registers `bdoc` (`0x100`), `book` (`0x101`), and
  `bpub` (`0x102`) over kn-ontology's core registry with reviewed vectors, and derives each through
  kn-ontology's key module. Typed fields use the pattern of their own kind.
- **Segmentation.** `book-ocr.segmentation` holds block ids and split points only. A block that
  prints no text is still listed. Limit: a correction that moves the split point inside a paragraph
  cut by the section cap is a new segmentation, so its parts are new.
- **History.** `book-ocr.publication-history` is an explicit input to `project` and `package`. The
  target's own history is only compared with the result, under a lock; a reset or a fork is refused.
  The default history id is `book-ocr:main`. The quick-start and merge steps name the earlier corpus
  history and `knowledge.zip` when they publish into the same work directory again.
- **Package `3.0.0`.** It holds the history, its segmentations, and exactly its current documents.
  The reader derives every key again, checks the kind of every document reference, and refuses
  members that differ only by case. Each build stages in its own directory.
- **Contract versions.** References, page citations, scan condition, review queue, and the four
  kn-ontology record families that hold keys move to `2.0.0`.
- **Removed for the owner's decision.** The unreleased migration code written earlier in this task;
  the reader of 2.x packages and of the `1.0.0` scan condition; the pins and the eleven
  schema files of earlier contract versions; `tests/fixtures/package/planted-2.0.0.zip.xz`; and the
  approval check's fallback to a vault written directly in `vault/`. `test_record_migration.py` became
  `tests/knowledge/test_record_snapshot.py`, a plain snapshot without the old-form normalizer.
- **Kept.** Release notes and task records of earlier versions, which describe published tags.

## Acceptance evidence

Status: accepted. CPU only, no model ran, on synthetic books, 2026-12-22, on the Linux development
host.

| Gate | Evidence |
| --- | --- |
| G1, every identifier site declared | `tests/contracts/test_identifier_inventory.py`: 450 sites in `identifier_inventory.tsv`, each with a role and disposition; planted undeclared producers and a content key hashed elsewhere are refused |
| G2 to G4, vectors, conflicts, evolution | `tests/contracts/test_keys.py` with the separate derivation in `tests/contracts/key_oracle.py`: positive and negative vectors, a planted collision that stays a conflict, and an added kind that changes no key |
| Every document ID is a `book` key that reproduces | The reader derives them again; `tests/knowledge_package/test_history.py` refuses a corpus its history does not support |
| Same bytes after resume and under CRLF | `tests/knowledge_package/test_publication.py` and `test_exact_bytes.py`: the same package SHA-256 |
| Restored text, inserted first part, forks, resets, citation, identical texts | `tests/recovery/publication/projection/test_history.py`, `tests/contracts/test_publication.py` |
| Offsets with front matter and supplementary characters | `tests/recovery/publication/projection/test_front_matter.py` |
| Merged run | `test_the_merged_documents_are_new_parts_keyed_by_the_merged_scan` |
| Case collisions, typed references, staging | `tests/knowledge_package/test_history.py` |
| Another package version refused | `tests/knowledge_package/test_package.py`, the `old schema` case |
| Gate commands | `make ci` passed every static gate and 1,119 tests |

The knowledge record digests were re-pinned. A capture from the 2.0.0 code and the current one, with
every key replaced by its canonical place, agreed on all 36 records. What differs is the keys, the
order they sort in, the schema versions, and kn-ontology 3.0.0's new fields.

What would overturn this: a document key the reader derives differently from the writer, two
platforms that give one input different package bytes, or a real run whose package does not verify.
No real book was packaged here; `shared-key-release` does that.

## Handoff

`make plan-status` before the work: 2 tasks, 2 agent and 0 human (CLEAR 1, RUN NEEDED 1).
After: 1 task, 1 agent and 0 human (RUN NEEDED 1). The later
[release record](0092-shared-key-scheme-shared-key-release.md) packages the owner's local run and
marks `shared-key-scheme` `shipped`. KN Event Horizon's re-pin is its own work.
