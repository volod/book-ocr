# Multi-Scan Recovery

Two or more scans of one edition recover into separate runs. Three commands then answer the
operator's questions in order: which result to use, how to build one result from the best page
of each scan, and whether the final result is good enough to keep. The promise and its boundary
are in the [specification](../../../design/spec.md#multi-scan-recovery). Operator steps are in
the [usage guide](../../../guide/usage.md#several-scans-of-one-book).

| Command | Make target | Writes |
| --- | --- | --- |
| `book-ocr scan-compare RESULT RESULT... [--out DIR] [--label NAME]...` | `make compare-scan RESULT RESULT... [SCAN_OUT=DIR]` | `scan-comparison.json` and `scan-comparison.md`, by default under `$DATA_DIR/book-ocr/scan-compare-<UTC time>/` |
| `book-ocr scan-merge --in RESULT --in RESULT... --out DIR [--dry-run]` | `make merge-scan RESULT RESULT... [SCAN_OUT=DIR]` | `DIR/scan-comparison.*`, `DIR/merge-plan.json`, `DIR/source/merged.pdf`, `DIR/runs/<run>/`; the Make target also publishes the vault, corpus, and `DIR/knowledge.zip` |
| `book-ocr scan-approve RESULT [--sample N] [--seed S] [--reviewer NAME] [--agent-verdicts FILE] [--status]` | `make approve-scan RESULT [SCAN_SAMPLE= SCAN_SEED= SCAN_REVIEWER= SCAN_STATUS=1]` | `<run>/approval/approval.json`, `approval.md`, `prompt.md`, `sample/<page>.txt` |

A RESULT is a run directory, a quick-start work directory holding one run, or a merge output
directory holding one run under `runs/` (`src/book_ocr/recovery/multiscan/results.py`). A
comparison needs the run's structure, which `book-ocr structure` writes; it reads the quality
manifest and review queue when present. Make treats positional result directories as goals, so
`make/multiscan.mk` turns every other goal into an argument, as `quick-start` does for its PDF.
GNU Make reads `--in` and `--out` as its own options, so the Make targets take the results as
positional arguments and the output directory as `SCAN_OUT`. Quick-start now names its work
directory `quick-start.<pdf-stem>.<random>`, so the two results of two scans are told apart.

## Compare

`src/book_ocr/recovery/multiscan/` reads each run once into page profiles (`profile.py`). A
profile holds the page's printed number, whether the folio was read on the page or fitted by
the structure, its content words, failure, coverage, uncertain spans from the quality manifest,
and the vault detectors' scan defects on it, including the first copy of a duplicate.

`groups.py` groups the pages that show one page of the edition. Text decides identity, because
the folio is the reading most often wrong on a damaged scan:

1. a duplicate joins its first copy;
2. pages of different scans join when their word-bigram Jaccard similarity reaches `0.5`,
   shortlisted through an index that skips bigrams on more than 64 pages;
3. groups whose printed numbers agree join unless both have at least 12 content words and
   their similarity is below `0.2`; such a pair is a recorded `SlotConflict` and both pages stay;
4. a page with too little text and no number joins another scan's page at the same place: the
   same numbered page before it and the same count of pages after it.

A group takes the printed number its pages vote for. A folio read on the page counts twice, and
one the structure fitted counts once. `align.py` sorts the groups into slots by that number; an
unnumbered slot sorts after the numbered page before its first page, and front pages sort
before roman and arabic numbers.

`rank.py` ranks each slot's candidates by a fixed order of readings: recovered, not dark or
partial, has content words, no unread region, fewer uncertain spans, more content words.
Candidates equal on all six tie and go to the preferred scan (fewest uncertain spans per content
word, then fewest failed pages), then the first copy. Nothing is averaged. A slot is `decided`
when one scan's best candidate beats every other scan's.

`recommend.py` says **use** a scan when no other scan holds a page with content that it lacks
and it leads (wins or ties) at least 98% of the slots it holds; otherwise **merge**, naming the
base scan and what each other scan supplies. It also flags a scan that shares less than half
its pages with the others, which may be another edition or a supplement. `report.py` writes the
JSON record (`book-ocr.scan-comparison`) and a short ASCII Markdown report: per-scan statistics,
printed pages lacked, pages no scan holds, conflicts, and up to 25 pages decided by quality.

## Merge

`compose.py` re-hashes each input's stored source and copies each slot's winning page byte for
byte, with PyMuPDF, into `DIR/source/merged.pdf`, in slot order. `merge-plan.json`
(`book-ocr.merge-plan`) records, for every merged page, the slot, printed page, input, source
digest, PDF page, and the reason it won. A printed page no scan holds stays missing.

`merge.py` then starts an ordinary run over the merged PDF under the first input's stage
profile. The run reuses committed stages from every input run. The run configuration's
`reuse_from` names the first input and the additive `reuse_also` field lists the rest; the
`ReuseIndex` in `pipeline/cache.py` searches them in order, and each reused stage record names
the run that supplied it. Recognition is keyed on the page image, so a copied page renders to
the same image and takes its reading from the input that read it; `render`, `signals`, and the
ledger stages repeat because they read the source. A profile that names a GPU engine still
checks the GPU before it starts, even when every reading will be reused. The plan records the
run directory before recognition starts, so rerunning with the same `--out` resumes the merge.
A rerun with other inputs, or after the merged PDF changed, is refused. The merge builds the
structure and review queue and records how many recognition stages were reused and recomputed.
Reviewer decisions of an input run do not carry into the merged run.

`make merge-scan` runs `scripts/multi-scan/merge.sh`. It does a dry run that writes the
comparison and plan, then the merge itself, then the quick-start review, publication, and export
steps from `scripts/quick-start/finish.sh`, which both flows source.

## Approve

`approval/` computes the checks (`checks.py`): every page recovered, review queue resolved,
vault validated (`vault/metadata/validation.json`), no scan defect that loses content, no
printed page missing, knowledge package verifies, and, for a merged run, the merge provenance.
`sample.py` draws a seeded sample (default 8 pages, seed from the run id). The sample is a
third the pages with the most uncertain spans, a third the merged pages decided by quality,
and the rest a seeded draw of pages with content. It writes each page's recovered text to
`approval/sample/`. `prompt.py` writes `approval/prompt.md`, which names each sample page's
image and text, a five-step verdict scale, and the exact `agent-verdicts.json`
(`book-ocr.scan-approval-verdicts`) to write, carrying a digest of the sample and its text.

`session.py` walks the operator through each warning or failure, then each sample page, asks
whether to wait for a second opinion from Claude Code or another model that reads images, and
records the verdict. A verdict file is folded in only when its digest matches the current
sample. An approval is refused while a failed check has not been accepted with a stated reason,
and the `book-ocr.scan-approval` contract refuses the same. The record binds the verdict,
answers, reviewers, and sample to the digests of the run configuration, structure, quality
manifest, review queue, reviewer decisions, vault validation, knowledge package, and merge
plan, whichever exist. `--status` exits 0 only for an approved record whose artifacts are
unchanged; otherwise it names what changed. No command sends anything to a model: handing the
prompt to an agent is the operator's act.

## Verification

- `tests/recovery/multiscan/test_compare.py`: the synthetic edition from
  `src/book_ocr/testing/multiscan.py` (a worn scan with the cover, a repeat of pp. 3-4, and two
  low-confidence pages; a clean scan without the cover and p. 9) keys every page to its slot,
  counts the repeat once, reports each gap, recommends a merge naming the worn scan's cover and
  p. 9, recommends a complete clean scan alone, gives one result for either input order, and
  flags a scan that shares no page.
- `test_align.py` and `test_rank.py`: text over a fitted folio, a conflict, a noisy reading
  joined by its number, copies, place-matched short pages, plates, and each ranking reading.
- `test_merge.py`: every merged page decodes to its planted page and winning scan, all twelve
  recognition stages are reused from the input that read them, the planted text and printed
  pages come back, a rerun resumes, and other inputs or a changed merged PDF are refused.
- `approval/test_session.py`: a scripted session writes a record bound to the artifacts, a
  failed check blocks approval until accepted with a reason, an agent file is prompted, folded
  in, or ignored for another sample, and an approval turns stale when the quality manifest
  changes.
- `tests/recovery/pipeline/test_reuse_runs.py`, `tests/cli/test_multiscan.py`, and
  `tests/cli/test_merge_scan.py`: reuse from several runs, the commands, the Make targets, and
  the merge script's order and resume.

## Findings

- On the synthetic clean scan, the structure fitted printed p. 9 onto the page after p. 8, which
  prints p. 10, because the gap sits at the scan's edge. A folio-first alignment then put that
  page in the wrong slot whenever the clean scan was the first input. Grouping by text first,
  with read folios outvoting fitted ones, gives the same slots in either order.
- A `resolve` stage can be reused from an input that read a different scan when the merged page
  has the same page id and the same blocks. That is the content-addressed cache working: the
  key covers every input, so the output is the same.
- The real-scan comparison and merge of the two development scans is the open
  `multi-scan-target-run` task in the [plan](../../plan.md).
