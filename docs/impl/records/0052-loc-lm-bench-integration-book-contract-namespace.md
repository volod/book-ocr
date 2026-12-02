# 0052 -- book-contract-namespace

## Work contract

```markdown
#### book-contract-namespace

Verify the namespace adoption and mounted workflow against the release candidate once loc-lm-bench
has the newer consumer checkout. [Namespace record](records/0032-scanned-book-recovery-book-contract-namespace.md)

- Serves: `loc-lm-bench-integration` -- [Stage 2 loc-lm-bench integration](../design/spec.md#stage-2-loc-lm-bench-integration)
- Agent status: CLEAR
- Requires: `book-ocr-release-candidate`
- Dependencies: The loc-lm-bench owner supplies a revision with a dependency pin to the release
  candidate (and later to the final release), a `book_app` mount, updated export readers, and
  parity and contract fixtures.
- User-visible outcome: loc-lm-bench can recover a scan through its mounted command and ingest a
  projected corpus from the pinned release.
- Scope boundary: verify the pin, mounted parity, and the consumer's contract tests. loc-lm-bench
  owns its implementation, lockfile, and human gold verification against the release corpus.
- Data and artifact paths: the standalone release wheel and the consumer's synthetic fixtures
  and dependency lock.
- Execution path: run the consumer's mounted CLI parity and contract tests against the pinned
  release and record the consumer revision, library tag, and fixture results.
- Acceptance gates: both CLIs produce identical artifacts from the same inputs apart from run
  identity and wall-clock fields. The consumer reads shared PDF citations and renamed references
  and markers. The fixture verifies page provenance and the consumer's gold-span and egress rules.
- Documentation target: [Library interface](current/book-recovery/library-interface.md).
```

The owner asked on 2026-12-02 to implement this task before its prerequisite leaves the plan:
bind book-ocr's latest `main` into loc-lm-bench in place of the release candidate for now,
integrate and run both repositories, fix what the integration finds on either side, and give
both Stage 2 tasks a working integration. The owner granted write access to the loc-lm-bench
checkout for this. Record [0032](0032-scanned-book-recovery-book-contract-namespace.md) holds the
library-side rename this task verifies.

## Implementation and decisions

The release candidate does not exist yet, so the consumer pin is book-ocr's `main` at
`a1678be13fede481f59d0db7e25a44550415ccd1` (the merge of the Stage 1 ontology work), as the owner
asked. Everything the task's gates check was run against that commit. Only the release-candidate
pin itself stays open.

### loc-lm-bench (consumer, branch `llb-57-bo-integration` from `adc7f91`, uncommitted)

The consumer's own [adoption record](https://github.com/volod/loc-lm-bench/blob/main/docs/impl/records/0003-adhoc-book-ocr-contract-adoption.md)
holds its side. In summary:

- `make lock-book-ocr` moved `uv.lock` from `4c6b1bb` to `a1678be` and moved no other package.
  The library's new `rdflib` requirement was already locked.
- Against the new pin, 2 test modules failed to import and 5 tests failed: `book_ocr.cli.app` is
  gone (`book_app` is the one app), the synthetic book's page constants moved to
  `testing.synthetic_pages`, markers are `{{book-ocr-marker:...}}`, the page manifest is
  `book-ocr.page-manifest`, and the consumer's registry entry `llb.book-references` no longer
  matched `BookReferences`, whose id const is `book-ocr.references`.
- The registry now holds the library's family under the library's id. A family's schema URN takes
  its namespace from the id's first segment, so the consumer's export is byte-identical to
  `schemas/book-ocr.references/1.0.0.schema.json`.
- Every import that reached past the library interface moved onto it:
  - `project.constants.PARSER` became `contracts.projection.BOOK_OCR_PARSER`.
  - The `runner.default_registry` monkeypatch became `cli.context.set_stage_registry` in a
    parent callback that wraps both command paths.
  - The orphaned-decision test uses `testing.review_run.write_orphaned_queue`.
  - The writer-parity test compares whole run trees instead of the internal decisions path.
- One internal use is left: a retrieval-comparison fixture binds a planted projection to a
  generated PDF's digest. The pinned public fixture cannot express that (see below).

### book-ocr (this repository, branch `bo-04-integration`, uncommitted)

- `testing.projected.write_projected_document` takes `source` and `source_sha256`. They bind a
  planted document to a source PDF as `project_corpus` binds a projection to its scan (the
  citation `source`, `diagnostics.source_sha256`, and the metadata payload digest). A malformed
  digest is refused. The consumer can drop its last internal import once its pin includes this
  change.
- `tests/recovery/test_mounted_parity.py` pins the library half of "the mount may set the data
  root and must add nothing else". A mount whose callback points `DATA_DIR` at another directory
  publishes the same run, vault, and corpus bytes as the plain command.
- `tests/recovery/test_project.py` pins the fields the consumer reads from untyped sidecar data:
  - the metadata sidecar's exact key set, with `source_system` a non-local system (the consumer
    keeps an acquired document's earlier revisions only for such a system);
  - every citation block's `block_id`;
  - every marker row's `reason`, `block_id`, `start`, and `end` against the token it locates;
  - `diagnostics.source_sha256` as the source PDF's digest, which the consumer uses to pair a
    projection with its own conversion of the scan.

  None of these changes a contract; the tests pin what the library already writes.
- The owner's reinstall of the consumer's engine environments printed a `missing an upload
  date` warning for every common package the PyTorch index mirrors (Pillow alone drew about 75).
  The survey passed each vendor index whole with `unsafe-best-match`. It now takes only an
  environment's undated pins from the vendor, each through its project page
  (`survey/envs.py`, `install_command`), with a regression test in
  `tests/recovery/test_survey_commands.py`. The resolutions are unchanged: the same packages at
  the same versions for all three vendor-index environments, with the warnings gone
  ([tool selection](../current/book-recovery/tool-selection.md#how-a-candidate-is-installed)).

### Decisions

- The release-candidate requirement stays. The owner's request moved the pin, not the gate, so
  the task stays open for that one step.
- No compatibility alias returns. A references sidecar carrying `llb.book-references` is refused
  by the consumer's bundle reader (new consumer test). A consumer corpus or run written under the
  extraction-era pin is re-run and re-projected. The library already refuses to resume such a
  run (record [0032](0032-scanned-book-recovery-book-contract-namespace.md)).
- Engine environments installed before the rename hold `llb-freeze.txt`. The library then reads
  the dewarper version as `installed`, and that value enters the `variants` stage's cache key. A
  reinstall writes `book-ocr-freeze.txt`; the consumer's docs say so. No reader for the old name
  is added, as 0032 decided for every pre-release identifier. The owner reinstalled the
  consumer's environments the same day: all nine carry `book-ocr-freeze.txt`, and the library
  reads page-dewarp 0.3.4 and PaddleOCR 3.7.0 again.

## Acceptance evidence

Status: accepted on 2026-12-02 at the release candidate `v1.0.0rc1` (`4bd2b00`). The table
below is the `main` pin's evidence; the [release-candidate pin](#release-candidate-pin) section
repeats every gate at the tag.

Host: the RTX PRO 3000 Blackwell Generation Laptop GPU (12 GB, driver 620.70.06) with an Intel
Core Ultra 7 265HX, on 2026-12-02. The consumer ran on CPython 3.13.18, this repository on 3.12.3.

| Gate | Result |
| --- | --- |
| Identical artifacts on both command paths | The consumer's parity test sends one planted 11-page book through run, review queue, structure, render, validate, and project under `llb book-ocr` and under `book-ocr`, both given the planted engines by `set_stage_registry`. Every run, vault, and corpus byte agreed apart from the run id and wall-clock fields, and the mount's data root was in effect. The library's own `test_mounted_parity.py` held the same with the data root moved |
| The same on the target scan | `make book-ocr` in the consumer (the mount) ran the release-candidate MinerU Standard profile (MinerU 4.2.3; ONNX on WebGPU over Vulkan on the NVIDIA GPU, llama.cpp under its GPU policy) on six frozen-pilot pages: PDF 18, 131, 258, 768, 963, and 1006. All 36 stages finished in 49 s wall (45.6 s of engine time, 102 blocks), with no stage failed. The consumer's review-queue, structure, render, and validate targets reported zero findings. The standalone `book-ocr` from the same pinned wheel, run with `--reuse-from` on the mounted run, reused 36 of 36 stages, so every cache key agreed. Its vault and corpus matched byte for byte apart from the run id, the wall clock, and the processing report's reuse counts |
| Shared PDF citations | Both repositories' citation models have the same field set, and every projected sidecar validates as the consumer's `PdfCitations`. On the target-scan projection, the consumer's cited-corpus reader verified each of the 7 documents' page partitions, citing exactly the 6 pages |
| Renamed references | The consumer registers `book-ocr.references`, and its schema export equals the library's byte for byte. A staged projection's bundle reads every references sidecar through the registry (7 of 7 on the target-scan projection). A sidecar carrying the old id is refused |
| Renamed markers | The consumer's tests read `MARKER_PREFIX` and `marker_token` from `contracts.markers`. Every library reason has an explicit gold-span decision on the consumer side, and an undecided reason refuses |
| Page provenance | On the synthetic book a lexical hit traces to its PDF page and ledger block. On the target-scan projection, 62 of 62 chunks carry PDF pages, all within the six recovered |
| Gold-span and egress rules | A gold span over the open dispute is refused before and after a reviewer revision. The `local-only` fine-tune export is refused. On the target-scan projection the corpus egress gate refused all 7 `local-only` documents. The real pages produced no marker (MinerU reports no confidence), so marker refusal rests on the synthetic book |
| Consumer suite | Every test in the consumer's book, review, RAG, graph, gold-set, artifact, and prep directories passed at the pin, and again with this repository's working tree installed in place of the pin. The consumer's `make ci` passed on the final tree (5,000 tests passed, 4 skipped, with the artifact contracts current), and so did its `make lint-md` |
| Library gate | `make ci` passed: format, lint, mypy, complexity, shell lint, 0 broken links, 0 plan and register findings, 25 contract families with 0 findings, and 684 tests. `make quality` passed with 91.20% branch coverage against the 90% floor, Markdown lint, and both distributions. The rebuilt wheel passed `tests/wheel_smoke.py` in a fresh Python 3.12 venv in 8.7 s with a 297 MB peak |

Each test added for this task failed once with its seam broken on purpose and passed again once
the file was restored byte for byte. The breaks and their failures are listed in the
[Stage 2 audit record](0053-loc-lm-bench-integration-stage-2-implementation-audit.md).

What would overturn these results:

- a stage the standalone run had to recompute;
- any parity difference outside the run identity, the wall clock, or reuse provenance;
- a consumer read that its contract test does not cover.

### Release-candidate pin

The owner tagged `v1.0.0rc1` on `main` at `4bd2b00`. loc-lm-bench, on branch
`llb-58-book-ocr-rc` from its `main` at `735f55a` (uncommitted), made these changes:

- It replaced the bare git source with `tag = "v1.0.0rc1"`. `make lock` moved only `book-ocr`,
  from `a1678be` to `4bd2b00`.
- `make venv` installed the tag. `llb book-ocr info` reports `1.0.0rc1`.
- `tests/llb/rag/book_fixture.py` moved onto
  `write_projected_document(source=..., source_sha256=...)`. Every `book_ocr` import of the
  consumer is now on the library interface.

| Gate at the tag | Result |
| --- | --- |
| Consumer tests | The book, review, RAG, graph, gold-set, artifact, and prep test directories passed, among them the parity test and every contract test. `make ci` passed: ruff, mypy (1,519 files), 0 spec-plan and toolchain findings, artifact contracts current with external validation, and 5,000 tests passed with 4 skipped |
| Identical artifacts on both command paths, on the target scan | `make book-ocr` through the mount recovered PDF 18, 131, 258, 768, 963, and 1006 with the release-candidate MinerU Standard profile on the NVIDIA GPU (WebGPU over Vulkan, vendor 0x10de; llama.cpp under its GPU policy): 36 of 36 stages in 48.7 s wall, 44.8 s of engine time, 102 blocks. The standalone `book-ocr` of the same tag, run with `--reuse-from`, reused 36 of 36 stages. The corpus was byte-identical (28 files). The vault differed only in the processing report's reuse counts, and the run only in `reused_from` |
| Consumer reads | The review queue, structure, render, and validate targets reported zero findings. `make book-ocr-project` wrote 7 `local-only` documents and `make ingest-corpus` ingested 7 of 7. The cited-corpus reader verified each citation partition over exactly the six pages, all 62 chunks carry PDF pages, the bundle read 7 citation and 7 references sidecars through the registry, and the egress gate refused all 7 documents |
| Knowledge package through the mount | `llb book-ocr package` on the mounted run and `book-ocr package` on the standalone run each wrote 33 members. Every member except the metadata sidecars, which name the run, had the same SHA-256 |

## Handoff

Closed. The next re-pin is the final `1.0.0` (`book-ocr-release`), and a re-pin whose results
differ from these reopens the check. Closing this task, `stage-2-implementation-audit`, and
`book-ocr-release-candidate` took the plan from 10 tasks (4 agent, 6 human) to 7 (2 agent,
5 human). The registry marks `loc-lm-bench-integration` shipped, linked to
[consumer verification](../current/book-recovery/library-interface.md#consumer-verification).
