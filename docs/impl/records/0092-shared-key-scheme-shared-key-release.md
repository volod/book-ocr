# 0092 -- shared-key-release

## Work contract

The original plan task:

```markdown
#### shared-key-release

KN Event Horizon and other consumers need a tagged release with the new package contract digests,
proven on a real book.

- Serves: `shared-key-scheme` -- [Shared key scheme](../design/spec.md#shared-key-scheme)
- Agent status: RUN NEEDED
- Dependencies: The accepted
  [key adoption](records/0091-shared-key-scheme-adopt-kn-ontology-keys.md). The owner's local
  full-merged run under `DATA_DIR`. The owner reviews the prepared release and pushes the `v3.0.0`
  tag.
- User-visible outcome: Release `3.0.0` with notes that name the document ID, file name and history
  changes, the package and export contract versions, and the contract and registry digests a
  consumer pins. The notes say that no earlier package or record is read.
- Scope boundary: The version, release notes, wheel build, installed smoke, and a package of the
  local full-merged run that records only counts. No page image or recovered text is committed, and
  nothing reads data from an earlier version.
- Data and artifact paths: `pyproject.toml`, `docs/releases/3.0.0.md`, `schemas/`,
  `$DATA_DIR/release-3.0.0/<run-id>/`.
- Execution path: Rebuild the review queue of the local full-merged run, and package it twice as a
  first publication and once more continuing that history. Count documents, publications and
  evidence spans. Move the unreleased notes to the release notes. Build the wheel from a clean
  copy of the tree, since an old `build/lib` adds removed modules to it. Install it in a clean
  environment, and run the public API and standalone CLI tests.
- Acceptance gates: The local package verifies at `3.0.0`, all three builds have the same package
  SHA-256, and the record gives the counts. The reviewed production vectors are published. The
  installed wheel reports `3.0.0` and verifies the synthetic package. The notes list the digests KN
  Event Horizon pins. `make ci` and `make quality` pass.
- Documentation target: [Knowledge package](current/book-recovery/knowledge-package.md) and the
  release notes.
```

The owner asked on 2026-12-22 for an audit of the `shared-key-scheme` implementation, with no code
kept for data of earlier versions, then for the `3.0.0` release to be prepared and this task
removed from the plan. The owner reviews, pushes, and tags after this record. It was opened after
the first edits, not before them.

## Implementation and decisions

### Audit

The audit read the key, segmentation, and history contracts, the projection, the package writer and
reader, the commands, the quick-start and merge scripts, their tests, and the current docs against
the [specification](../../design/spec.md#shared-key-scheme).

| Finding | Resolution |
| --- | --- |
| `validation_path` still found a vault written directly in `<run>/vault/`, the 1.x layout, when the run had no identity record. Record 0091 and the release notes said that fallback was gone | Only `vault/<folder>/` is searched, and a run without a validated vault returns none. The regression case failed before the fix |
| The docs still gave the 1.x `<run>/book/` vault path, listed the ontology records and the review queue at `1.0.0`, and told a reader how to regenerate older exports | Corrected or removed |
| Record 0091 was marked accepted with two unfilled placeholders | Filled from the run it describes |
| The Git tag `v2.1.0` is published without release notes, and its distribution reports `2.0.0` | The 3.0.0 notes list what it added. The tag is unchanged |

No reader, writer, schema file, fixture, or migration code of an earlier version remains. Three
things that name an old form stay on purpose, because each one refuses it: the `codec.legacy`
refusal category, which kn-ontology defines; the negative vectors that hold a 2.x document ID; and
the package reader's error that names both versions. The scoring code reads two forms of a
pilot reference page. That is outside this scheme and was not changed.

### Release

- The version is `3.0.0` in `pyproject.toml` and `uv.lock`, and nothing else in the lock changed.
- `docs/releases/unreleased.md` became `docs/releases/3.0.0.md`.
- `shared-key-scheme` is `shipped` in the registry.
- The real run was copied before its review queue was rebuilt, so the 2.x run, its package, and its
  approval stay as they were.

## Acceptance evidence

Status: accepted, except the tag, which is the owner's. CPU only, no model ran, 2026-12-22, on the
Linux development host (Intel Core 5 210H, 14 GB RAM, Python 3.12).

### Real book

The input is the full merged run of
[record 0084](0084-multi-scan-recovery-multi-scan-target-run.md#full-book-merge-and-review), with
source SHA-256 `1591ddcc...`. `book-ocr review-queue build` rebuilt the queue in 64 s with no open
entry. `book-ocr package` then wrote the package twice as a first publication, and once more with
`--history` naming the first.

| Count | Value |
| --- | --- |
| Pages read, of the source's pages | 1,050 of 1,050 |
| Package members | 3,318 |
| Documents, parts, and publications | 827 each, all current, in one segmentation |
| Evidence spans in the ontology | 9,472 over 71 documents |
| Evidence spans in the graph | 84,451 over 818 documents |
| Spans in the reference sidecars | 12,912 over 720 documents |
| Spans outside their document | 0 |

- All three packages have the package SHA-256
  `b05dd52df2b4bd9a922414d441ab337671a0a8483e1d231d7625e184ab14be2d` and the same archive bytes.
- A build took 3 min to 3 min 10 s with a peak of 0.9 GB. The archive is 86 MB. The installed wheel
  verifies it in 6 s.
- The installed wheel refuses the run's earlier `2.1.0` package and names both versions.

No text was corrected in this run, so the real book shows an unchanged history only. A correction, a
restored text, and a new segmentation are tested on synthetic books
([record 0091](0091-shared-key-scheme-adopt-kn-ontology-keys.md#acceptance-evidence)).

### Release build

- The static gates of `make ci` passed. All 1,120 tests passed, run as six parallel shards of the
  suite, with 92% combined line and branch coverage against the 90% floor. Markdown lint and the
  in-tree build passed. These are the parts of `make ci` and `make quality`; the two targets were
  not run as single commands.
- The wheel was built from a clean copy of the tree. It holds the 590 files of `src/book_ocr/` and
  nothing else in the package.
- In a new Python 3.12 environment with the locked runtime requirements, `book-ocr info` reports
  `3.0.0`. `tests/wheel_smoke.py` passed from an empty directory. It covers the public API, the
  standalone commands, four vault profiles, and the synthetic package.
- The twelve contract digests and the key registry digest in the release notes equal the installed
  wheel's. All 39 schema exports equal the files in `schemas/`.
- The reviewed production vectors for `bdoc`, `book`, and `bpub` ship in
  `src/book_ocr/contracts/keys.py`.

What would overturn this: a build of the same run and history with another package SHA-256, an
evidence span that does not open in its document, or a tagged tree whose digests differ from the
notes.

## Handoff

`make plan-status` before the work: 1 task, 1 agent and 0 human (RUN NEEDED 1). After: 0 tasks in
both lanes. The owner reviews the change, pushes it, and tags `v3.0.0`. KN Event Horizon and
loc-lm-bench re-pin in their own repositories
([consumer checks](../../releases/3.0.0.md#consumer-checks)).
