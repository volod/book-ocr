# Shared Key Scheme Specification

## Work contract

Direct request (2026-12-20) from the owner, as part of a study across KN Event Horizon,
book-ocr, and kn-ontology. Identifier size affects database index effectiveness and how clearly a
cross-reference can be checked, not only bytes. kn-ontology is the core of the system, so its key
scheme comes first and book-ocr follows. Update the book-ocr specification and plan so the
refactoring can start here after kn-ontology.

KN Event Horizon's `docs/impl/records/0124-adhoc-compact-key-study.md` holds the measurements.
kn-ontology's `docs/impl/records/0020-adhoc-key-scheme-specification.md` holds the scheme
decisions. This record covers the book-ocr part and changes the specification and plan only.

## Implementation and decisions

Identifier and digest inventory in `src/book_ocr/` at `v2.0.0`:

| Value | Form | Role under the scheme |
| --- | --- | --- |
| Document ID and corpus file name | `book-<16 hex>-<16 hex>.md`: 64 bits of the SHA-256 of `<source sha256>:<node id>:<part index>`, then 64 bits of the text SHA-256 (`recovery/publication/projection/identity.py`) | Content keys: document part `bdoc` and document revision `book` |
| Source checksum, manifest member digests, contract schema digests | 64 hex digits | Integrity digests, unchanged |
| Stage cache keys, parameter digests, approval artifact digests | 64 hex digits | Integrity digests, unchanged |
| Block ID, structure node ID, printed-page locator | `p0001-b0000`, `book/chapter-1` | Positional and logical identifiers, unchanged |
| Run ID | 12 hex digits | Producer-native, unchanged |
| Approval sample seed | First 8 hex digits of a SHA-256, read as an integer | Not an identifier, unchanged |

Package byte counts, measured in the KN record: in a real 85 MB package, 64-hex values are 1.7
percent of the bytes. `ontology/book.ttl` is 58.6 percent 64-hex, because every concept IRI repeats
the source checksum. kn-ontology `3.0.0` removes the checksum from the IRI. The size of the
document ID matters less than its shape: it is the one book-ocr identity that other records cite,
and it does not show its kind.

Decisions recorded in the [specification](../../design/spec.md#shared-key-scheme):

- book-ocr registers `bdoc`, `book`, and (after the audit) `bpub` in its range `0x100` to `0x1FF`
  of the kn-ontology registry.
- The document key keeps the `book-` prefix, and the file name adds `.md`. A changed text still
  gives a new file, and an unchanged ledger still gives the same name.
- Package references declare their accepted kinds. The knowledge package moves to `3.0.0`, and the
  release ships a migration tool for document IDs beside kn-ontology's tool.
- The ZIP container is unchanged. The owner has not decided on compressing it, which would replace
  the same-bytes promise with same member bytes and manifest. That question is not part of this
  change.

## Audit and second opinion

On 2026-12-20 the owner asked for an audit against big-data practice and a second opinion from the
Codex `gpt-6.3-astra` model. KN Event Horizon's record 0124 holds the measurements and the full
Codex findings. Codex found these problems on book-ocr's side, and each one changed the
[specification](../../design/spec.md#shared-key-scheme):

- `revision_of` is inferred from files already in the output directory
  (`recovery/publication/projection/identity.py`), while the package build projects into a fresh
  directory. A text history of A, B, A has no single correct predecessor. Publications are now a
  third kind, `bpub`, chained by their predecessor, and the history is an explicit input.
- The document key and the `.md` file name were one value. They are now separate codecs, and
  references carry only the key.
- The package schema is already `2.1.0` (`contracts/package.py`), while KN pins `2.0.0`. The
  migration tool reads both versions by their own contract digests.
- The citation enters the projected text as a printed title, so a citation change makes new
  revisions. The specification now says so instead of excluding citations everywhere.
- Text written in text mode and member paths that may differ only by case are now covered by an
  exact UTF-8 LF rule and a case-insensitive collision check.
- The predictable staging location is now writer-specific staging.
- Positional part indexes now carry an explicit continuity rule.
- In place of a universal crosswalk, the release ships a migration tool. It commits crosswalks for
  its fixtures, and owners generate private crosswalks locally.

A second Codex pass reviewed the final text and found two blockers on book-ocr's side. First,
positional `bdoc` keys could join unrelated histories when a part is inserted, because the part
index counts from zero within a node (`identity.py`). The recipe now includes `segmentation_sha256`,
a digest of a retained segmentation descriptor. Second, publication histories lacked a name and
validation rules, so `bpub` now includes `history_id`. Every history has one root and one head and
no forks, an unchanged head reuses its publication, and publication uses compare-and-swap. The pass
also required exact byte rules (UTF-8 without a BOM, LF, a final-newline policy, and complete pinned
inputs) and evidence offsets in Unicode scalar values that include front matter. It added a
historical compatibility matrix that tells the producer release from the package schema: schema
`2.0.0` comes from book-ocr `1.0.0` and schema `2.1.0` from book-ocr `2.0.0`. Reviewed production
vectors must exist before the release tag.

## Acceptance evidence

Accepted as a specification change. `make lint-spec-plan` reports no findings. The plan has two
agent tasks under `shared-key-scheme`.

## Handoff

The plan went from 0 to 2 tasks (2 agent, 0 human; 1 CLEAR, 1 RUN NEEDED):
`adopt-kn-ontology-keys` and `shared-key-release`. The audit rewrote both scopes and kept the
count. The new capability `shared-key-scheme` is
`planned`. The kn-ontology `v3.0.0` tag gates the first task. KN Event Horizon re-pins the
`3.0.0` package in its `compact-keys` group.
