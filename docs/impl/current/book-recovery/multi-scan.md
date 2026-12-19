# Multi-Scan Recovery

Two or more scans of one edition recover into separate runs. Three commands then answer the
operator's questions in order: which result to use, how to build one result from the best page
of each scan, and whether the final result is good enough to keep. Each step names the book by
its [citation](citation.md). The promise and its boundary
are in the [specification](../../../design/spec.md#multi-scan-recovery). Operator steps are in
the [usage guide](../../../guide/usage.md#several-scans-of-one-book).

| Command | Make target | Writes |
| --- | --- | --- |
| `book-ocr scan-compare RESULT RESULT... [--out DIR] [--label NAME]...` | `make compare-scan RESULT RESULT... [SCAN_OUT=DIR]` | `scan-comparison.json` and `scan-comparison.md`, by default under `$DATA_DIR/book-ocr/scan-compare-<UTC time>/` |
| `book-ocr scan-merge --in RESULT --in RESULT... --out DIR [--dry-run] [--override-edition REASON]` | `make merge-scan RESULT RESULT... [SCAN_OUT=DIR] [SCAN_OVERRIDE_EDITION=REASON]` | `DIR/scan-comparison.*`, `DIR/merge-plan.json`, `DIR/source/merged.pdf`, `DIR/runs/<run>/`; the Make target also publishes the vault, corpus, and `DIR/knowledge.zip` |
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
For HTML tables, matching and word counts use the visible text nodes. The stored reading stays
available for review with its table markup and embedded images.

`groups.py` groups the pages that show one page of the edition. Text decides identity, because
the folio is the reading most often wrong on a damaged scan:

1. a duplicate joins its first copy;
2. `text_match.py` joins pages of different scans when their word-bigram Jaccard similarity
   reaches `0.5`. The strongest pairs join first, shortlisted through an index that skips
   bigrams on more than 64 pages. From each match it follows consecutive pages in both scans
   when they share at least 64 bigrams, score at least `0.30`, and have no disagreeing read
   folios. A gap, a repeat, or insufficient overlap stops that walk;
3. groups whose printed numbers agree join unless both have at least 12 content words and
   their similarity is below `0.2`; such a pair is a recorded `SlotConflict` and both pages stay;
4. a page with too little text and no number joins another scan's page at the same place: the
   same numbered page before it and the same count of pages after it.

A group takes the printed number its pages vote for. A folio read on the page counts twice, and
one the structure fitted counts once. `align.py` sorts the groups into slots by that number.
An unnumbered slot follows its nearest numbered predecessor across the scans that hold it.
The predecessor's slot can supply a folio another scan missed. Front pages sort before Roman
and Arabic numbers.

`rank.py` ranks each slot's candidates by a fixed order of readings: recovered, not dark or
partial, has content words, no unread region, fewer uncertain spans, more content words.
Candidates equal on all six tie and go to the preferred scan (fewest uncertain spans per content
word, then fewest failed pages), then the first copy. Nothing is averaged. A slot is `decided`
when one scan's best candidate beats every other scan's.

`compare.py` also names each scan by its citation and relates every pair (`relations.py`). It
reads each run's identity through `identity/match.py` (`run_identity`): a record that is missing
or stale is computed again with the local rules, as publication does, so the comparison may
write `metadata/document_identity.json` into an input run. Each pair gets the relation
`book-ocr identify-match` prints, with its reason, shared text-key tokens, anchor Jaccard, and
shared ISBNs (`ScanRelation`).

`recommend.py` says **use** a scan when no other scan holds a page with content that it lacks
and it leads (wins or ties) at least 98% of the slots it holds; otherwise **merge**, naming the
base scan and what each other scan supplies. It also flags a scan that shares less than half
its pages with the others, which may be another edition or a supplement. The recommendation
then names every pair that is not one edition (`other-edition` or `conflict`) and every pair the
records leave `uncertain` or `unrelated`. A supplement scan of missing pages shares no text and
reads `unrelated`, so it is named for the operator to check but never refused. `report.py`
writes the JSON record (`book-ocr.scan-comparison`) and a short ASCII Markdown report: each
scan's citation and level, the relation table, per-scan statistics, printed pages lacked, pages
no scan holds, conflicts, and up to 25 pages decided by quality.

## Merge

`merge.py` writes the comparison first, then refuses inputs that are not one edition
(`MergeRefusedError`, exit `2` from the command) unless the operator states a reason
(`--override-edition`, `SCAN_OVERRIDE_EDITION`). The plan keeps every pair's relation and the
reason; the `book-ocr.merge-plan` contract refuses a plan that merges such a pair without one.
`compose.py` re-hashes each input's stored source and copies each slot's winning page byte for
byte, with PyMuPDF, into `DIR/source/merged.pdf`, in slot order. `merge-plan.json`
(`book-ocr.merge-plan`) records, for every merged page, the slot, printed page, input, source
digest, PDF page, and the reason it won, and each input's citation. A printed page no scan
holds stays missing. `plan.py` reads and writes the plan and finds it from a merged run
(`<out>/merge-plan.json` above `<out>/runs/<run>`). Identification uses it: when the plan's
merged digest equals the run's source digest, the identity record sets `scan.merged` and lists
each input's citation and source digest in `derived_from`. The citation itself comes from the
merged run's own pages.

`merge.py` then starts an ordinary run over the merged PDF under the first input's stage
profile. The run reuses committed stages from every input run. The run configuration's
`reuse_from` names the first input and the additive `reuse_also` field lists the rest; the
`ReuseIndex` in `pipeline/cache.py` searches them in order, and each reused stage record names
the run that supplied it. Image-based recognition is keyed on the page image, so a copied page
can take the reading from the input that read it. Source-dependent stages, including hybrid
recognition with its native PDF reading, run again. A profile that names a GPU engine still
checks the GPU before it starts, even when every reading will be reused. The plan records the
run directory before recognition starts, so rerunning with the same `--out` resumes the merge.
A rerun with other inputs, or after the merged PDF changed, is refused. The merge builds the
structure and review queue and records how many recognition stages were reused and recomputed.
Reviewer decisions of an input run do not carry into the merged run.

An engine reading also carries the resolved upright turn in its effective parameters. Reuse
can match that turn and the page image across PDF page numbers even when the signal files carry
different page IDs. The merged stage record binds the new page's full inputs.

`make merge-scan` runs `scripts/multi-scan/merge.sh`. It does a dry run that writes the
comparison and plan, then the merge itself, then the quick-start review, publication, and export
steps from `scripts/quick-start/finish.sh`, which both flows source.

## Approve

`approval/` computes the checks (`checks.py`): the book identified, every page recovered,
review queue resolved,
vault validated (`vault/metadata/validation.json`), no scan defect that loses content, no
printed page missing, knowledge package verifies, and, for a merged run, the merge provenance.
The identity check reads the current identity record. It passes for an `isbn` or `title`
citation, names a merged result's inputs, and warns for a `content` or `scan` citation or for
a merge that crossed editions on an override. The session asks whether the citation names the
book the operator holds. A no turns the check into a failure. Correct the fields with
`make identify-scan` or record a reason to accept the failure.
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
answers, reviewers, sample, and the result's citation to the digests of the run configuration,
identity record, structure, quality manifest, review queue, reviewer decisions, vault
validation, knowledge package, and merge plan present when the checks start. Replacing,
removing, or adding an artifact during or after the session makes the record stale. The contract is
`contracts/scan_approval.py`. `--status` exits 0 only for an approved record whose artifacts are
unchanged; otherwise it names what changed. No command sends anything to a model: handing the
prompt to an agent is the operator's act.

## Verification

- `tests/recovery/multiscan/test_compare.py`: the synthetic edition from
  `src/book_ocr/testing/multiscan.py` (a worn scan with the cover, a repeat of pp. 3-4, and two
  low-confidence pages; a clean scan without the cover and p. 9) keys every page to its slot,
  counts the repeat once, reports each gap, recommends a merge naming the worn scan's cover and
  p. 9, recommends a complete clean scan alone, gives one result for either input order, and
  flags a scan that shares no page. The worn scan's cover is the title page and the edition's
  last page prints a colophon (`src/book_ocr/testing/imprint.py`), so the worn and clean scans
  read `same-edition` by their shared ISBN, the clean scan's citation names its edition without
  a title, and a scan of the next edition (`SECOND`) reads `other-edition` and is named in the
  recommendation.
- `test_align.py` and `test_rank.py`: text over a fitted folio, a conflict, a noisy reading
  joined by its number, copies, place-matched short pages, plates, and each ranking reading.
- `test_merge.py`: every merged page decodes to its planted page and winning scan, all twelve
  recognition stages are reused from the input that read them, the planted text and printed
  pages come back, a rerun resumes, and other inputs or a changed merged PDF are refused. The
  merged result carries the worn scan's citation with both inputs in `derived_from`, an ordinary
  run names none, another edition is refused until a reason is given, and the approval's
  identity check names the inputs and warns on an override.
- `approval/test_session.py`: a scripted session writes a record bound to the artifacts, a
  failed check blocks approval until accepted with a reason, a citation the operator rejects
  blocks approval, an agent file is prompted, folded
  in, or ignored for another sample, and an approval turns stale when the quality manifest
  changes.
- `tests/recovery/pipeline/test_reuse_runs.py`, `tests/cli/test_multiscan.py`, and
  `tests/cli/test_merge_scan.py`: reuse from several runs, the commands, the Make targets, and
  the merge script's order and resume, the printed citations and relations, the refusal and
  its override, and the override reaching both merge steps.

## Findings

- On the synthetic clean scan, the structure fitted printed p. 9 onto the page after p. 8, which
  prints p. 10, because the gap sits at the scan's edge. A folio-first alignment then put that
  page in the wrong slot whenever the clean scan was the first input. Grouping by text first,
  with read folios outvoting fitted ones, gives the same slots in either order.
- A `resolve` stage can be reused from an input that read a different scan when the merged page
  has the same page id and the same blocks. That is the content-addressed cache working: the
  key covers every input, so the output is the same.
- The front-matter diagnostic paired the shorter scan's title leaf with the wrong cover
  because the weaker match came first. The strongest pair now aligns the two title leaves.
  Numbering also stopped a stray Arabic locator from moving Roman page vii out of the contents.
  The corrected 28-page diagnostic preserved every selected raster.
  [Diagnostic evidence](../../records/0084-multi-scan-recovery-multi-scan-target-run.md#front-matter-diagnostic)
- A body window around the missing chapter recovered six additional shared pages using
  adjacent text matches. The shorter scan supplied all 38 pages of the chapter in that window.
  [Body-window evidence](../../records/0084-multi-scan-recovery-multi-scan-target-run.md#body-window-diagnostic)
- On 2026-12-12, CUDA recovery of both development scans gave a `same-text` relation with
  five shared tokens and anchor Jaccard 0.9100. The 1,050-page merge reused every layout
  reading and its validated local-only package identified the book at level `isbn`. The
  eight-page audit recorded `needs-work` after finding four mismatches, including facing-page
  bleed and table footnote errors. [Full-book evidence](../../records/0084-multi-scan-recovery-multi-scan-target-run.md#full-book-merge-and-review)
- On 2026-12-19 the repeat CUDA recovery on an RTX 4060 Ti read the opening folio in both
  scans, and the merge covered printed pages 1 through 1033 in order. An empty queue still
  left table and column errors in five of eight sampled pages.
  [Coverage and visual checks](../../records/0086-adhoc-opening-folio.md#merged-coverage-and-audit)

## Agent-only recheck

The [usage guide](../../../guide/usage.md) describes the external agent protocol.
With `--agent-only`, sampling adds all applied agent pages after the seeded selection.
The prompt includes separately stored captions in the transcription. Caption text does
not affect page ranking. The sample digest includes artifact digests, sampled images and
resolved records. Regenerating the sample rejects stale responses. Missing images,
unapplied decisions and duplicate or incomplete judgments cannot earn approval.

The session records the named agent and leaves operator answers empty. Any warning,
failed check, non-match or explicit hold yields `needs-work`. The status command checks
freshness independently of that verdict. A passing sample cannot certify every cell.

## Offline recovery release

The [release command](../../../guide/usage.md#release-a-recovered-edition) reads a
published merge. It checks the input fingerprints, selected PNGs, validation record,
package source and currentness of any existing approval. The guide uses a packaged
Markdown template and local counts. The archive materializes the source PDF, excludes
hidden vault settings and uses the same image for reader and vault when hashes agree.
It includes a SHA-256 list. A sibling temporary ZIP must pass CRC verification before
replacement. This is a local reading distribution, not a resumable pipeline backup.

The searchable layer uses an embedded Unicode font, page labels and the inferred
hierarchy as bookmarks. Search positions and inferred headings remain approximate.
The UTF-8 copy retains page boundaries, table cells and explicit captions. Numeric
disagreement compares multisets of OCR table numbers without inferring correctness.
The synthetic two-scan release test verifies archive links, counts, portable source
and hashes, including a refusal that preserves the previous ZIP.
