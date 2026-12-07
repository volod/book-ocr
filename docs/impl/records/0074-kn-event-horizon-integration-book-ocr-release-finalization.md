# 0074 -- book-ocr-release-finalization

## Work contract

````markdown
#### book-ocr-release-finalization

Stage 1 is qualified by the agent's audit
([record 0049](records/0049-pdf-source-ontology-stage-1-implementation-audit.md)) and closes with
one final release whose build holds both Obsidian checklists: the app checklist of
[record 0058](records/0058-scanned-book-recovery-book-vault-obsidian-acceptance.md) and the
ontology views of [record 0063](records/0063-pdf-source-ontology-book-ontology-vault-review.md).
The [Obsidian app check](current/book-recovery/structure-and-rendering.md#obsidian-app-check)
([record 0064](records/0064-scanned-book-recovery-book-obsidian-app-harness.md)) works both
checklists in the pinned Obsidian with the network off. On the release build its verdicts
replace the structural ones, and a re-render needs no owner app session.

The tag identifies the standalone command, library, export contracts, knowledge package, and
fixtures that passed. Since the candidate, several things changed:

- the corpus projection's documents and node ids
  ([record 0059](records/0059-scanned-book-recovery-book-note-boundary-continuity.md),
  [record 0060](records/0060-scanned-book-recovery-book-chapter-heading-recovery.md));
- the package schema, `1.1.0`
  ([record 0061](records/0061-kn-event-horizon-integration-book-package-scan-defects.md)),
  then `2.0.0` with the `kn-ontology.*` contracts
  ([record 0069](records/0069-kn-ontology-extraction-kn-ontology-record-contracts.md));
- the library's module paths, moved by the package layout, and one command form, removed, with no
  alias kept. Stage 4 moved the source-agnostic ontology core to `kn_ontology`.

The release is therefore a breaking change for both consumers. Both pin `v1.0.0rc1`:

- A consumer that imports any module below `book_ocr` outside the stable surface
  (`project_info`, `cli`, `contracts`, `testing`, `support`) fails, because the module moved into
  the recovery or knowledge domain.
- loc-lm-bench's `book-ocr-review-queue` target called `review-queue <run-dir>`; the queue is now
  `review-queue build <run-dir>`.
- KN's reader pins package schema `1.0.0` and the candidate's digests, so it refuses the
  release's `2.0.0` package with its `kn-ontology.*` members.

The release notes carry the migration they need. Until both consumers move, the release serves
neither, and `kn-event-horizon-integration` cannot ship. The agent commits here, and changes or
opens a pull request against a consumer repository, only when the owner asks.

1. Agent: fold the limits the fix tasks recorded into record 0049's map as a regression fixture
   or a stated non-goal, and run `make ci`. The routed fixes have landed: anchor placement
   ([record 0065](records/0065-scanned-book-recovery-book-vault-block-anchors.md)), locator
   navigation ([record 0066](records/0066-pdf-source-ontology-book-concept-locator-navigation.md)),
   and index attribution
   ([record 0067](records/0067-pdf-source-ontology-book-index-entry-attribution.md)). The last
   re-render passes both checklists in the app on the current digests. A code change before the
   tag re-renders the vaults and reruns `make book-obsidian-harness`.
2. Agent: prepare the release -- the version bump, the release notes drawn from the
   [changes since the candidate](../releases/unreleased.md) with a migration table from every
   moved import path and removed command form to its replacement (including the paths that
   moved to `kn_ontology` and the `kn-ontology.*` contracts), the release checklist,
   `make quality`, and the clean-venv wheel run of recovery, ontology, profiles, and packaging
   with the knowledge package.
3. Owner: review the checklist -- every acceptance on the same build, schemas and contracts
   frozen, the wheel run green, and the kn-ontology tag verified -- and choose the version.
   Merge into `main` and push the book-ocr tag there.
4. Agent, in each consumer when the owner asks: re-pin to the tag, list every `book_ocr` import
   and `book-ocr` command form against the release notes' migration table, move them, and run
   the consumer's checks. A consumer gets kn-ontology through book-ocr and pins it itself only at
   the reference the release names
   ([pinning rule](../design/kn-ontology.md#dependency-and-pinning)).
   - loc-lm-bench: its book seam tests, the mounted CLI parity test, `make ci`, and record 0052's
     run on the six frozen-pilot pages of the target scan -- `make book-ocr` through the mount on
     the GPU, then the standalone `book-ocr` with `--reuse-from`, then both knowledge packages.
   - KN: compare every contract digest with the release notes, run `tests/books/` and `make ci`,
     and repeat both staged imports (the fixture package and the `local-only` pilot package).
5. Agent: update the consumer-verification section and the KN integration design, mark
   `kn-event-horizon-integration` shipped with its current-state link, and close this task with
   its record.

- Serves: `kn-event-horizon-integration` -- [Stage 3 KN Event Horizon integration](../design/spec.md#stage-3-kn-event-horizon-integration)
- Agent status: HUMAN-GATED
- Dependencies:
  - Agent support is ready: the four ontology-profile vaults and a corpus vault of the handbook
    and the planted companion book, re-rendered after record 0067; both checklists with verdicts
    and their local companions under `$DATA_DIR/book-ocr/`; the content and assertion audits; the
    cross-check flag measurement (9 of 33 confirmed, the check stays opt-in,
    [record 0063](records/0063-pdf-source-ontology-book-ontology-vault-review.md)); the accepted
    pilot comparison ([record 0050](records/0050-scanned-book-recovery-book-pilot-reference-transcription.md));
    and the changelog since the candidate.
  - In KN, its plan tasks
    [`book-ocr-release-repin`](https://github.com/volod/kn-event-horizon/blob/main/docs/impl/plan.md#book-ocr-release-repin)
    and
    [`book-package-scan-condition`](https://github.com/volod/kn-event-horizon/blob/main/docs/impl/plan.md#book-package-scan-condition)
    (which waits on KN's `book-package-archive-load`).
  - In loc-lm-bench, a re-pin task in its own plan, as record 0052's handoff names it
    ([record 0052](records/0052-loc-lm-bench-integration-book-contract-namespace.md)).
  - Human steps that gate completion: the owner's review, merge, and tag of step 3, and the
    owner's request before the agent changes a consumer repository in step 4.
- User-visible outcome: one tagged release whose wheel, package schema, ontology contracts,
  fixture package, vault, ontology views, and exports hold on both checklists, and whose notes
  tell a consumer what moved and where. loc-lm-bench and KN each lock that tag, import and call
  only what the [library interface](current/book-recovery/library-interface.md#python-api) and
  the command list offer, and pass their book checks against its fixtures; KN reads the `2.0.0`
  package with its scan-condition record and `kn-ontology.*` members.
- Scope boundary: in scope -- the steps above and the folding of their findings into the Stage 1
  map; the version in `pyproject.toml`, the release and installation notes, and the tag; each
  consumer's pin and lock, every `book_ocr` import and `book-ocr` command form it uses moved onto
  the final interface, and KN's pinned package version and contract digests; on this side the
  consumer-verification section, the KN integration design, and the registry. Out of scope --
  KN's archive load and export exclusion (KN tasks), any new capability for book-ocr or a
  consumer, and any alias or shim in book-ocr for a moved path or removed form: a consumer that
  needs something the library interface lacks routes it through the specification as an
  interface change.
- Data and artifact paths: here, `pyproject.toml`, the release notes under `docs/releases/` (the
  final notes replace `unreleased.md`), the git tag, the two checklists and
  `pilot-acceptance.json` under `samples/aerospace-engineering/`, record 0049 and the named
  tasks' records, `docs/impl/current/book-recovery/library-interface.md`,
  `docs/design/kn-event-horizon.md`, the registry, and a task record. In loc-lm-bench,
  `pyproject.toml`, `uv.lock`, the `llb book-ocr` mount, `make/data-prep/book.mk`, and its book
  tests. In KN, `pyproject.toml`, `uv.lock`, `src/kn/books/contract.py`, and `tests/books/`.
- Execution path: steps 1-5 above.
- Human step: the owner's review, merge, and tag of step 3, and the owner's request for each
  consumer change in step 4.
- Acceptance gates:
  - Release: `book-vault-obsidian-acceptance` (record 0058) and `book-ontology-vault-review`
    (record 0063) hold on the release build in the app check; every limitation they record is a
    regression fixture or a stated non-goal in record 0049's map; `make quality` passes on the
    tagged commit; the wheel writes a fixture package whose hashes verify and whose schema
    matches the committed one; every acceptance names the same build, and each change since the
    candidate is listed with the checks it re-ran and, for a moved interface, its replacement.
  - Consumers: each consumer's lock names the final tag and its `make ci` passes; no consumer
    imports a path outside the library interface or calls a removed command form;
    loc-lm-bench's standalone run reuses every stage of the mounted run, the corpus is
    byte-identical, and the two packages agree in every member but the run's metadata; KN's
    digests equal the release notes, its reader verifies the `2.0.0` package, its
    scan-condition member, and its `kn-ontology.*` members, and both imports reproduce with a
    repeat reported `not_modified`; a result that differs from the candidate's is explained in the record.
  - The registry marks `kn-event-horizon-integration` shipped with its current-state link.
- Documentation target: [Book recovery](current/book-recovery.md),
  [library interface](current/book-recovery/library-interface.md), and its
  [consumer verification](current/book-recovery/library-interface.md#consumer-verification).
````

## Implementation and decisions

The owner selected `1.0.0`, reserved the review, commit, and release, and requested in-place
consumer migrations after publication. The original `v1.0.0` tag resolved to
`2257c174eb5de89f6c81051bba656b0015767b52`, whose Python distribution declares `1.0.0rc1`.
The owner removed the GitHub tag. `git ls-remote --tags` confirmed that `v1.0.0` is free upstream.
The owner will refresh the stale local tag after pulling.

The first app run stopped while generating its synthetic vaults. The fixture builder still
imported `OntologyProfile` from the removed `book_ocr.knowledge.vault.metadata` module. It now
uses the documented `book_ocr.knowledge` export. A subprocess regression test failed before
the change with `ModuleNotFoundError` and passed after it wrote the plant session manifest.
This change affects the harness fixture builder and leaves the release wheel's source intact.

## Acceptance evidence

Status: open.

### Release checklist

- [x] Set the project and lockfile version to `1.0.0`.
- [x] Confirm the upstream `kn-ontology` tag resolves to the locked `c14010b` commit.
- [x] Run `make ci` and `make quality` on the release tree.
- [x] Smoke-test the wheel in a clean venv and compare the fixture with the committed schemas.
- [x] Re-render the target scan and run both Obsidian checklists on the release build.
- [ ] Owner reviews the build and publishes the approved `main` commit under the release tag.
- [ ] Re-pin both consumer checkouts and complete their acceptance runs.

### Wheel and contracts

On 2026-12-07, `make lock` changed only the local `book-ocr` version. `make bootstrap` and
`make build` installed and built `1.0.0`. The wheel installed in a fresh Python 3.12.16 venv
with `kn-ontology` distribution `0.1.0` from the locked `v1.0.0` Git reference. `book-ocr info`
reported `1.0.0`. From an empty directory, `python -I <checkout>/tests/wheel_smoke.py` passed
the planted recovery and resume, review, projection, all four ontology profiles, and the
CPU-only Tesseract native, raster, and mixed controls.

The wheel produced a 26-member planted package and a 30-member scan-condition package, both
under schema `2.0.0`. `read_package` verified each member. A separate check read all member
hashes and matched the eight manifest digests with the release notes and committed schema
files. The 16 schema-bearing records in the planted package and the 18 in the scan-condition
package each validated against the committed JSON Schemas. All 29 schema exports from the
installed wheel matched the committed schemas byte for byte. A differing schema, digest, or
member would fail the check.

### Repository gates

`make -j2 ci quality` passed 796 tests in each gate after the harness fix. Coverage with
branch measurement was 91.55% against the 90% floor. Formatting, lint, mypy (489 files),
complexity, shell lint, Markdown, links, plan integrity, the closed-research register, and
all 29 schema families passed. The build wrote the `1.0.0` wheel and source distribution.
The rebuilt wheel's 497 payload files and distribution metadata match the tested installation
byte for byte. The tagged-commit gate remains open until publication.

### Obsidian re-render

On 2026-12-07 the installed `1.0.0` wheel re-rendered all 1,067 pages of the aerospace
engineering handbook from the prepared run with scan-condition findings. Rendering and
validation ran on the GeForce RTX 5050 Laptop host, using the CPU and reusing the recovery
records. Each profile (`core`, `tag-ontology`, `open-ontologies`, `ontomark`) rendered with
`--page-fallback` and validated with zero findings and six known warnings. The corpus vault
validated with the handbook and the planted six-page companion, for 1,073 pages.

`make book-obsidian-harness` ran all nine sessions with Obsidian 1.15.1 and the network off.
Of the 34 app-checkable items, 33 matched the recorded passes. The sole exception is A11,
the existing captionless margin icon. All 17 plants returned their expected results, and
A17, A22-A24, and V01 passed. The PDF viewer screenshots for A01-A03 showed PDF pages 69,
691, and 750 with printed folios 52, 678, and 737, respectively. The verdict file binds the
app observations to the new vault digests. Any additional mismatch or failed plant would
reopen the app gate.
[App verdicts](../../../samples/aerospace-engineering/obsidian-harness-verdicts.json)

For V11, the 853 reading notes and 1,463 concept notes in `core` matched the previously
reviewed vault byte for byte. All 6,656 locators kept the same concept, heading, sub-entry,
printed page, and PDF mapping across the ontology schema change. The same 20 entries from the
seed 67 sample retain their assessed attribution on this build. A changed note, heading, or
locator would reopen that judgement.
[Previous V11 review](0067-pdf-source-ontology-book-index-entry-attribution.md#acceptance-evidence)

### Consumer preflight

The prepared KN checkout at `f732e98` uses one `book_ocr` module, its fixture helper. The
loc-lm-bench checkout at `5a5f75c8` uses 22 modules, seven with moved paths, plus the removed
queue invocation in its Make target and parity test. The KN fixture helper and all 45
loc-lm-bench import targets resolve at the documented destinations in the installed wheel.
Both consumers still pin the candidate. A direct call to KN's package reader refused the
wheel's planted `2.0.0` package with `package_version`, before staging any evidence. KN's
open `book-package-archive-load` acceptance remains a prerequisite for its scan-condition task.

## Handoff

The plan still has one human-assisted task and zero agent tasks. The owner reviews, commits,
and publishes the approved build from `main`. After publication, verify the tag and run the
consumer migrations and checks in the two prepared checkouts. `kn-event-horizon-integration`
remains open pending publication and both consumer gates.
