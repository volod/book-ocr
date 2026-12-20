# book-ocr Implementation Plan

Forward-only: this file describes work that remains. Available behavior and durable results belong
in [current-state documentation](current.md). Product behavior and evaluation belong in the
[specification](../design/spec.md). Research questions that stopped, with what would reopen them,
belong in the [closed-research register](future-research.md).

Every task serves a capability from the
[capability registry](../design/spec.md#capability-registry). Capability groups follow registry
order in both lanes. Prefer required work whose start prerequisites are satisfied.

Task fields, statuses, ordering, and the capability-gap lifecycle are defined in the
[planning workflow](../guide/planning-workflow.md). Run `make plan-status` to view lane counts and
the highest-priority candidate in each lane after filtering open task prerequisites. Check its
external and manual dependencies before starting.

## Agent Implementation Tasks

### Shared key scheme -- `shared-key-scheme`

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

#### shared-key-release

KN Event Horizon and other consumers need a tagged release with the new package contract digests
and a migration tool proven on a real book.

- Serves: `shared-key-scheme` -- [Shared key scheme](../design/spec.md#shared-key-scheme)
- Agent status: RUN NEEDED
- Requires: `adopt-kn-ontology-keys`
- Dependencies: The owner's local full-merged run under `DATA_DIR`. The owner reviews the prepared
  release and pushes the `v3.0.0` tag.
- User-visible outcome: Release `3.0.0` with notes that name the document ID, file name and history
  changes, the package and export contract versions, the contract and registry digests a consumer
  pins, and the migration tool's use.
- Scope boundary: The version, release notes, wheel build, installed smoke, and a migration of the
  local full-merged run that records only counts. No page image or recovered text is committed.
- Data and artifact paths: `pyproject.toml`, `docs/releases/3.0.0.md`, `schemas/`,
  `$DATA_DIR/release-3.0.0/<run-id>/`.
- Execution path: Run the migration tool on the local full-merged package, and count document IDs
  and evidence spans by status. Build the wheel, install it in a clean environment, and run the
  public API and standalone CLI tests.
- Acceptance gates: Every `2.0.0` document ID and evidence span of the local run gets a status, and
  the record gives the counts per status. An entry without a verified key carries its reason. The
  reviewed production vectors are published. The installed wheel reports
  `3.0.0` and verifies the synthetic package. The notes list the digests KN Event Horizon pins.
  `make ci` and `make quality` pass.
- Documentation target: [Knowledge package](current/book-recovery/knowledge-package.md) and the
  release notes.

## Human-Assisted Tasks

No open tasks.
