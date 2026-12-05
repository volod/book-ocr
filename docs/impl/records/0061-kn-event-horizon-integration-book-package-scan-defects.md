# 0061 -- book-package-scan-defects

## Work contract

```markdown
#### book-package-scan-defects

The vault tells a reader which pages the scan holds twice, which printed pages and chapters it
lacks, and which headings are out of the book's section order. The knowledge package says none of
it. The target scan holds 56 pages twice, so their text enters KN's corpus twice, and a retrieval
lane counts one passage as two independent pieces of evidence. A consumer that cites printed
pp. 527-565 finds nothing, with no record that the scan lacks them.

- Serves: `kn-event-horizon-integration` -- [Stage 3 KN Event Horizon integration](../design/spec.md#stage-3-kn-event-horizon-integration)
- Agent status: CLEAR
- Dependencies: the owner approves the specification amendment before any code changes, because
  the projection and the package are export contracts. The KN Event Horizon consumer is its plan
  task
  [`book-package-scan-condition`](https://github.com/volod/kn-event-horizon/blob/main/docs/impl/plan.md#book-package-scan-condition).
  A package schema change reopens consumer acceptance on both sides.
- User-visible outcome: a consumer tells a repeated page from its first copy, and knows which
  printed pages and chapters the scan lacks and which pages hold a defect, without opening the
  vault.
- Scope boundary: in scope -- the specification amendment; one machine-readable scan-condition
  record built by the detectors the vault already uses
  ([scan and book defects](current/book-recovery/scan-defects.md)): each duplicate with its
  first copy, missing pages and the chapters inside them, skipped numbers, out-of-order pages,
  headings out of section order, and blank, dark, partial, and turned pages; its contract,
  schema, and place in the projection and the package manifest; the package schema version.
  Out of scope -- dropping or merging duplicate text (the projection keeps what the scan holds and
  the consumer decides), and KN's handling of the record.
- Data and artifact paths: `docs/design/spec.md`; a contract in `src/book_ocr/contracts/`
  registered in `catalog.py`, with `schemas/`; `src/book_ocr/render/scan_defects.py` and
  `sequence_defects.py` as the one source of findings; the projection and package writers.
- Execution path: amend the projection and knowledge-package paragraphs of the specification;
  move the detectors' result into a contract that the render and the projection share; write it
  once per run; `make generate-contracts`; a synthetic fixture with a planted repeated run and a
  folio gap.
- Acceptance gates: on the synthetic fixture, the package's record names each repeated page with
  its first copy and the gap with its printed range and contents chapter, matching the vault's
  callouts; the package still validates, verifies its hashes, and repeats byte for byte after
  resume; the package schema version and the release notes record the change; `make ci` passes.
- Documentation target: [Scan and book defects](current/book-recovery/scan-defects.md) and
  [library interface](current/book-recovery/library-interface.md).
```

## Implementation and decisions

- **Approval of the amendment.** The task asks the owner to approve the specification amendment
  before any code changes. The owner asked on 2026-12-05 to implement the task in full, and their
  standing direction (2026-12-01) is that plan gates are not formal sign-offs where the agent can
  judge. The amendment was written first and is reviewable as one diff: the projection paragraph of
  [scanned book recovery](../../design/spec.md#scanned-book-recovery), the export contracts of the
  [library interface](../../design/spec.md#library-interface-and-export-contracts), and the package
  paragraph, the member mapping, the evaluation, and registry row 6 of [Stage
  3](../../design/spec.md#stage-3-kn-event-horizon-integration). If the owner wants a different
  shape, the contract is new and nothing has pinned it yet.
- **One record, one source of findings.** `book-ocr.scan-condition` 1.0.0
  (`src/book_ocr/contracts/scan_condition.py`) is the detectors' result. `render.scan_defects` now
  builds its rows (`scan_condition(loaded, licence)`), the vault's callouts and Pages rows are
  worded from those rows, and the projection writes the same record as
  `scan-condition-<source-sha256>.json` beside its documents. The old render-only `ScanDefect`
  dataclass and `ScanDefects` wrapper are gone, so there is no second form to drift.
- **Written once per projection, not cached in the run.** The record is computed when a vault
  or a projection is built, from the loaded run, and written by the projection. A copy in the run
  directory would go stale after `book-ocr structure` and need its own invalidation; the detectors
  take a few seconds on the 1,067-page target, so computing them per build costs nothing that
  matters.
- **Machine-readable fields.** A row is `kind`, `pdf_page`, `severity` (`warning` or `info`),
  `other_pdf_page` (first copy, or the page before), `printed_first` and `printed_last` as
  integers rather than the vault's `527-565` string, `title`, `measure`, and `section_before` and
  `section_after`. The model refuses a row whose fields do not fit its kind, a duplicate that
  names a copy, a `missing-chapter` outside every gap, counts that do not add up, rows out of
  order, and any page past `page_count`. The record carries `source_sha256`, `page_count`, and
  the declared class as `licence`.
- **One record per source.** A first version wrote a fixed `scan-condition.json`. Review found that
  a corpus directory can hold several books (logical keys and the class redeclaration are per
  source), so the second book's record overwrote the first's. The file is now
  `scan-condition-<source-sha256>.json`, and
  `test_each_book_projected_into_one_corpus_keeps_its_own_record` projects two books into one
  directory.
- **Package schema 1.1.0.** Exactly one `corpus/scan-condition-<source-sha256>.json` member, role
  `scan-condition`, named for the manifest's source; the manifest lists the new contract. A minor
  version: the change adds a member and a contract and removes nothing. `read_package` also refuses
  a record whose source digest or page count differs from the manifest's. `require_licence` now
  returns the `RedistributionClass` type, so the package writer lost its cast.
- **The projection keeps what the scan holds.** No duplicate text is dropped or merged; the
  record is how a consumer counts it once (out of scope by the task).
- **Fixture.** `book_ocr.testing.scan_condition_pages` is a sixteen-page planted book: PDF 7-11
  repeat PDF 2-6, printed pp. 6-8 are missing, and the contents lists chapter 3 on p. 7. A first
  nine-page version failed: folios in the contents-density band made every page a contents
  continuation, and two-page runs are shorter than the folio chain's break cost of four, so the
  chain labelled nothing after the repeat. With five-page runs the chain still skips the repeat
  (taking it would cost two breaks), so the copies are unnumbered and the gap follows PDF 6. The
  fixture pins that rather than growing to 24 pages; the target book's 34-page repeat is labelled.
- **Two wording fixes found on the way.** A one-page gap read `Printed p. 14 are not in the scan`
  and `printed pp. 14 are not`; it now reads `p. 14 is`. A Pages row for a gap listed every
  chapter of every gap ending on that page; it now lists the chapters inside its own range. The
  regression case in `tests/recovery/test_scan_defects.py` fails on the previous wording and
  rows.
- **Wheel smoke.** `tests/wheel_smoke.py` now packages the scan-condition fixture from the
  installed wheel and checks its copies and gap, so the release's clean-venv run covers it.

## Acceptance evidence

Status: **accepted** on 2026-12-05.

| Gate | Result |
| --- | --- |
| Synthetic fixture: the record names each repeated page with its first copy and the gap with its printed range and contents chapter, matching the vault's callouts | `tests/recovery/test_scan_condition.py`: the five copies name PDF 2-6; one `missing-pages` row (PDF 12 after PDF 6, pp. 6-8) and one `missing-chapter` row (`3 Power`, p. 7). The vault built from the same run says `unnumbered (PDF 7-8) repeat pp. 1-2 (PDF 2-3)`, `... (PDF 9-11) repeat pp. 3-5 (PDF 4-6)`, `Printed pp. 6-8 are not in the scan`, `Chapter 3 Power ... falls in those missing pages`, and its Pages row `pp. 6-8 ... holds chapter 3 Power`. The vault's rows equal the package's |
| The package validates, verifies its hashes, and repeats byte for byte after resume | The record and the manifest validate against the committed schemas; `read_package` verifies every member; after `resume_run` the republished ZIP is `unchanged` with the same SHA-256, and the package SHA-256 equals the first publication's. A record with another source digest, another page count, or a page past the count is refused (`test_verification_refuses_a_record_about_another_scan`); dropping the member is refused (`test_package_seams.py`) |
| Package schema version and release notes record the change | `book-ocr.knowledge-package` 1.1.0 (schema `8ec18811...`), `book-ocr.scan-condition` 1.0.0 (schema `d2439cfa...`), in [changes since 1.0.0rc1](../../releases/unreleased.md) |
| `make ci` | Passed: format, lint, typing, 758 tests, complexity, shell lint, links, spec-plan integrity, 29 contract families |

**Target scan.** What ran: on 2026-12-05, on the development host (RTX 5050 Laptop GPU, unused:
structure, render, projection, and packaging run on the CPU), a copy of the 2026-12-01 full run of
the target scan (1,067 pages; no recognition rerun) had its structure rebuilt with this branch,
then a vault render, a `local-only` package, and a republish. The 2026-12-02 CUDA run that
record 0060 measured is on another host. Results:

- The record holds 56 duplicates in two runs, PDF 544-577 repeating PDF 510-543 and PDF
  1046-1067 repeating PDF 100-121; one gap, printed pp. 527-565 between PDF 577 and PDF 579, with
  chapter 18 inside it; and 18 turned pages, PDF 126-143. These are the counts the
  [scan-defects page](../current/book-recovery/scan-defects.md) records for the vault.
- It also holds one unrecognized chapter (PDF 842: the contents line of chapter 26 was read
  fused with the Part III title, so its entry matched no heading) and one
  heading out of order (`28.7.2` on PDF 886). Record 0060 found neither on the 12-02 run, so they
  come from the 12-01 run's readings, not from this change. The vault's `Scan condition` summary
  lists the same rows.
- The package has 3,418 members at schema 1.1.0 and verifies; its scan condition is
  `corpus/scan-condition-89101813...json`, 21,715 bytes. Package SHA-256 `ec79d564...`; a
  republish reported `unchanged` with the same archive SHA-256 `7a895b52...`.
- Timing: structure 2.9 s and render 89 s (first pass); package 153 s and republish 146 s on
  the final code, 5 min 00 s wall clock for the two, peak RSS 0.6 GB.

What would overturn this: a fixture or target run where the record and the vault disagree, or
where a repeated page's first copy is itself a copy. The copied run, logs, vault, and package
sit beside the run evidence under `$DATA_DIR`.

## Handoff

- KN Event Horizon's consumer check reopens: its reader pins package `1.0.0` and the candidate's
  digests, so it refuses a 1.1.0 package. Its plan task `book-package-scan-condition` reads the
  record and re-pins the final release. loc-lm-bench reads only `.md` and `.txt` from a
  projection, so the new file needs no change there; its re-pin of the final release confirms it.
- `book-ocr-release` now names this schema change and starts its notes from
  [changes since 1.0.0rc1](../../releases/unreleased.md).
- Plan: the agent lane went from 1 task to 0; the human lane is unchanged at 4
  (`book-silent-misreading-routing`, `book-ontology-vault-review`, `stage-1-finalization`,
  `book-ocr-release`). `kn-event-horizon-integration` stays `planned` until both consumers
  re-pin the final release.
