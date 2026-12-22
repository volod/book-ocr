# Uncertainty and review

`resolve` chooses the text both renderings will read for each block and records every
correction in an overlay over the raw ledger. The review queue reads that overlay and records
reviewer decisions in `review/decisions.json` for the next `resolve` pass. The optional `correct`
stage writes the model edits this seam reads
([evidence-constrained correction](correction.md)). Operator usage is the
[book-ocr guide](../../../guide/usage.md). The ledger they resolve is the
[block ledger](block-ledger.md).

## Where it lives

| Module | Owns |
| --- | --- |
| `src/book_ocr/recovery/resolve/apply.py` | The page rule: which edits attach, which are orphaned, which reading is primary |
| `src/book_ocr/recovery/resolve/spans.py` | How one primary reading is tiled into adopted and unresolved spans |
| `src/book_ocr/recovery/resolve/primary.py` | The configured reading, and the visible fallback when a block lacks it |
| `src/book_ocr/recovery/resolve/anchor.py` | The block digest an edit must match |
| `src/book_ocr/recovery/resolve/technical.py` | Spans a formula or a table holds open: disputed cells, contested captions, formula letters |
| `src/book_ocr/recovery/resolve/numbers.py` | The text a number parser reads, with a number an open span touches masked |
| `src/book_ocr/recovery/publication/vault/text/emitted.py` | Which formula or table structure a block publishes: as read, as corrected, or none |
| `src/book_ocr/recovery/publication/vault/text/structured.py` | A formula or table block written as structure or as its passage, for the vault and the corpus |
| `src/book_ocr/recovery/resolve/io.py` | Overlay, resolved text, model corrections, and the run-level reviewer file |
| `src/book_ocr/recovery/stages/resolve.py` | The `resolve` stage |
| `src/book_ocr/recovery/correct/` | The optional `correct` stage: proposals, the guard, and the adoption report |
| `src/book_ocr/contracts/resolve.py` | The four resolution families below |
| `src/book_ocr/recovery/review/` | Markers, crops, the quality manifest, and the review queue |
| `src/book_ocr/recovery/review/decide.py` | `apply_review_decision`: the one writer of a reviewer decision |
| `src/book_ocr/recovery/review/worksheet/session.py` and `server.py` | Local queue navigation, source evidence, and individual decisions |
| `src/book_ocr/cli/recovery/review_queue.py` | `book-ocr review-queue` |
| `src/book_ocr/contracts/review.py` | The queue and the quality manifest |

Tests: `tests/recovery/resolve/test_resolve.py`, `tests/recovery/resolve/test_stage.py`, `test_ledger_reuse.py`,
and `test_review_queue.py`. Model edits are `tests/recovery/correct/test_guard.py` and `tests/recovery/correct/test_stage.py`.
Technical content is `test_technical_content_audit.py`, `test_technical_review_rebuild.py`, and
`test_technical_seams.py`, over the planted scan in `technical_fixture.py`.
`tests/recovery/review/test_worksheet.py` exercises the worksheet through its HTTP endpoints.
See the queue reader and action strings in the
[library interface](library-interface.md#python-api).

## The resolution rule

The run configuration names the primary reading:

```yaml
primary:
  stage: ocr
  engine: <engine>
  variant: original
```

`stage` is `layout`, `ocr`, `formula`, or `table`, and that stage is configured before `resolve`.
`model` is optional; when it is set, the reading's model must match too. `by_page_class` maps a
page class to another primary. When `classes` ran earlier and that map is non-empty, the class
file is an input, so a class change re-resolves the pages it moves, and the page's primary class
wins. A block that does not carry the configured reading uses the first reading in engine,
variant, then model order, and the resolved block sets `fallback`. Falling back does not vote.

One reading is the primary reading: nothing else exists to agree with it. With two or more
readings, each character every other reading shares with the primary is an agreement edit. Its
`raw_text` equals its `replacement`, its evidence is `every reading agrees`, and its id is
`agreement:<block-id>:<start>:<end>`. Two of three agreeing does not outvote the third. An
uncertainty span of the primary stays unresolved unless an overlay edit covers those offsets. A
letter disagreement that is not an uncertainty span stays the primary reading, except inside a
formula ([technical content](#technical-content)).

A character another reading has and the primary lacks is a slice of no width on the primary.
It holds the primary characters on either side of that point, so `0.5` against `0.05` leaves
`.5` unresolved, and `3` against `-3` leaves the `3` unresolved. The review candidate is the
other reading over the same characters: `.05`.

The adopted `text` joins the adopted spans only. An unresolved span keeps the primary characters,
with `adopted` false and the uncertainty classes that cover it, and those characters are omitted
from `text`. Span offsets are into the primary reading. A rendering that shows only `text` drops
the unresolved characters; the span is what a later marker reads.

Reviewer edits win over model edits, and both win over agreement. A higher-precedence edit
consumes its whole span. The overlapped edit stays in its source file and is not applied. Between
edits of one author, the earlier start wins, then the edit id. A zero-width edit is an insertion.

## The overlay

An edit carries its author (`agreement`, `model`, or `reviewer`), the raw slice, the replacement,
and the evidence. It is anchored by the block id plus the digest of that block's region and raw
readings, in stored order. Ids follow geometry, so the id alone is not enough: a rebuild can give
a new block the old id.

| Anchor check | Orphan reason |
| --- | --- |
| The block id is gone | `block_missing` |
| The id is still there and the digest differs | `block_changed` |
| The digest matches and the raw slice does not | `raw_mismatch` |

Every orphan has `requeued` true. It is not applied to any other block, including one that kept
the old digest under a new id. Agreement edits are regenerated each run, so they are not orphaned.

Model edits arrive as `pages/<pNNNN>/corrections.json` (`book-ocr.model-corrections`) and are
read only when a `correct` stage is configured before `resolve`. Resolve does not produce
them. The `correct` stage does, and a refusal on that file becomes an unresolved span
([evidence-constrained correction](correction.md)). Reviewer decisions are
`review/decisions.json` (`book-ocr.reviewer-decisions`), a
run-level file outside the stage cache. The resolve key includes that page's decisions and no
other page's. A missing file digests the same as an empty list, so a file that does not edit a
page does not re-run it. An invalid file changes the key and the page fails until the file is
fixed. A new decision therefore re-runs exactly the pages it touches. The stage re-reads the
ledger after writing and refuses to continue if those bytes moved.

## Technical content

A formula's symbols and a table's cells are compared on their own structure, and that structure
is printed from the primary reading rather than from the adopted text. Resolve therefore holds
these open as well:

- **A disputed cell.** The cell is found in the primary text, row by row, and those characters
  stay unresolved with the dispute's classes. A cell the primary left blank or did not have, or
  whose text the primary text does not show, holds the whole reading open. Cells are compared on
  the expanded grid ([cell disputes](formulas-tables-figures.md#what-a-reading-carries)).
- **A contested table caption.** Two table readings whose captions differ on a digit, a sign, a
  decimal, or a symbol hold the whole reading open, because the caption is not in the text.
- **A formula letter.** Between two formula readings, a difference that holds a letter is open
  with class `symbol`, so `x_i` against `x_j` is not settled by the primary.

The stage identity is `book-ocr-resolve 2`, so a page resolved under the earlier rule resolves
again.

What a formula or a table block then publishes follows from its spans
(`src/book_ocr/recovery/publication/vault/text/emitted.py`). The vault, the corpus, and the resolved
score all ask the same function:

| Spans | Published |
| --- | --- |
| Every span primary or agreement | The engine's formula or grid |
| An overlay edit, nothing open | The structure read again from the corrected text by the engine-text parser; the engine's equation number and caption are kept where the text has none |
| A span still open | No structure. A formula is its passage, markers in place, beside its crop, never math around a marker. A table is its passage laid out as a Markdown grid when it still reads as rows, so a disputed cell is a marker inside its cell; otherwise the passage as written |

A low-confidence, orphaned, or empty block keeps its marker above the structure it publishes. A
contested caption is not printed; the crop beside the marker shows it.

A number is never read across an open span. The adopted text drops the span, so `Figure 12-3`
with its `3` open adopts as `Figure 12-`. Structure inference and figure numbering read the
number text instead (`src/book_ocr/recovery/resolve/numbers.py`): every run of letters, digits, and
number punctuation that touches an open span is one `?`. That caption is a numbered caption
whose number is unread. It gets no asset number and is not attached by proximity. A folio read
`125` with its `2` open is `?`, not printed page `15`. A citation whose number runs into a marker
is not linked ([cross-references](structure-and-rendering.md#cross-references)).

## How to run

`resolve` is an ordinary stage. It needs `blocks` before it, and a primary whose stage is also
configured before it:

```yaml
stages:
  - render
  - name: ocr
    params:
      engine: <engine>
      variant: original
  - blocks
  - name: resolve
    params:
      primary:
        stage: ocr
        engine: <engine>
        variant: original
```

The stage writes `overlay.json` and `resolved.json`, and the run publishes the same two files at
`pages/<pNNNN>/`. `pages/<pNNNN>/blocks.json` stays the raw ledger.

## Markers

A span the pipeline cannot read reliably is a short Markdown link, not a gap. The same line is
what a person sees in Obsidian and what a machine parses back:

```text
[!unreadable](source/book.pdf#page=3 "p0003-b0001 2-5") ![[review/p0003-b0001-s0002-0005.png]]
```

The link target is the run-relative stored PDF plus `#page=N`. The title is the block id and the
character offsets into the primary reading. The embed is optional. The span kinds are
`unreadable`, `low-confidence`, and `formula-table`. A page whose recognition failed uses
`page-failed`, described below.

An unresolved character span takes `formula-table` on a formula or table block, `unreadable` when
its text is blank, and `low-confidence` otherwise. An empty content block with no unresolved span
is `unreadable`, or `formula-table` when the block is a formula or table. Content here is body,
heading, caption, footnote, unknown, formula, and table. A figure, an ornament, a running header,
a page number, or neighbour-page bleed is not queued only because its text is empty. A primary
reading whose confidence is present and below 0.9, on non-empty content with no unresolved span,
marks the whole block `low-confidence` and keeps the text. A missing confidence does not route.
The 0.9 cut routes a span to review. It is not a probability of correctness. This engine labels
every block `body`, so a displayed relation is `low-confidence` until a layout stage names it
`formula`.

The passage a reader sees replaces each unresolved span with its marker. An empty passage is the
marker alone. A low-confidence block and an orphaned block prefix the marker and keep the text.
A candidate, when one exists, is the other reading of that span: the highest confidence, then
engine, then variant. For a whole block it is the strongest other reading whose text differs.

## The review queue

`book-ocr review-queue` reads a finished resolve and writes the queue, manifest, and crops. `review/queue.json`
(`book-ocr.review-queue` 2.0.0) is the workbench ledger. `metadata/quality_manifest.json`
(`book-ocr.quality-manifest` 1.0.0) lists the OCR uncertainty spans, one page per configured page,
and its `counts` equal the rows. Each page also carries `coverage`: `read`, `blank`, `omission`,
or `failed`. Each crop is `review/<block-id>-s<start>-<end>.png`: the block region padded by 16
pixels, clipped to the page, written as a grey PNG. The same span always gets the same name. An
unread region and a failed page use an id of the form `pNNNN-rMMMM`. A page with no render still
gets its marker and its row, with no crop. A rebuild deletes a crop the new queue does not name.
It leaves `review/decisions.json` in place.

The command runs after resolve. It exits 2 when the path is not a run, or when a configured page
is still unfinished. A page that failed terminally is included. The command prints kind counts and
coverage counts. It does not print the recovered text.

```sh
make book-ocr-review-queue BOOK_RUN=<run-dir>
make book-ocr-review-queue-open BOOK_RUN=<run-dir>
make book-ocr BOOK_RESUME=<run-dir>
make book-ocr-review-queue BOOK_RUN=<run-dir>
```

### Local worksheet

`book-ocr review-queue open <run-dir>` binds to `127.0.0.1` and prints the URL. The page shows
the reason, crop, raw and candidate readings, and any prior orphaned decisions. The source link
serves the selected PDF page from the run's verified source. Previous, Next, and Next pending
work in queue order. Opening starts at the first entry without a verdict. A frozen list of
entry IDs passed to `--sample` narrows navigation and writes to those entries.

Opening compares the saved queue with a read-only derivation from the run and checks resolved
anchors against the current ledger. The worksheet rejects a save if another session or the run
has changed the queue inputs. The save endpoint records one decision for the selected entry.
Read-only rows stay visible when there is no ledger block to anchor a correction.

The endpoint tests compare the queue and decision bytes for all four actions with a direct
library call. Three sampled crops and PDF pages from the scanned aerospace handbook matched the
run's stored crops and original PDF page renders. [Worksheet verification](../../records/0035-scanned-book-recovery-book-review-queue-worksheet.md)

### Reviewer edits

A worksheet decision on an OCR uncertainty becomes a reviewer edit. Accept raw writes the raw slice,
so an unresolved digit reappears. Accept candidate writes the other reading and refuses when
there is none. Enter
text writes one non-empty line. Mark illegible writes an `[!unreadable]` marker, so a passage
nobody could read stays visible. The Python writer also supports clearing an edit. The edit id is
`reviewer:<entry-id>`,
the author is `reviewer`, and the evidence is the decision token. A decision on a missing block
is refused. The raw ledger is not rewritten. The next `resolve` applies the edit, and a later
queue build drops a span that edit covers. A decision already on disk but not yet in the overlay
keeps its verdict, so reopening the queue resumes at the next pending entry.

An orphan comes back with its old decision shown and an empty verdict. When the block is still
there, the new entry is the block's current text and current anchor, so the next decision can
attach. When the block is gone, the old anchor stays and a new decision is refused.

## Recognition cross-check

Run `book-ocr structure <run-dir>` first, then build the queue with `--cross-check`.
`book-ocr review-queue open <run-dir> --recognition` opens only the resulting flags.
Pass `--sample <file>` with one flag ID per line to review a fixed sample.

| Reason | Evidence |
| --- | --- |
| `mapping-gap` | The index locator's printed page is not carried by exactly one linkable page of the run, read or fitted: the scan lacks it, holds it twice, or no note prints its text. |
| `index-term-absent` | The mapped page has resolved text but lacks the index heading, its concept label, and its printed aliases. The worksheet links both the index evidence and the mapped scan page. |
| `near-miss` | A phrase differs by one character in one token from a term expected on an indexed page or in a printed heading's section. Accepted taxonomy labels can extend the expected forms on indexed pages. Known spellings and conservative plurals are skipped. |
| `acronym-expansion` | A printed expansion conflicts with an acronym list, a glossary expansion, or another explicit introduction. |
| `symbol-unit` | An explicit unit in a running-text symbol definition differs from the listed units for that symbol. |

Each flag cites projected character offsets, the supporting block and PDF page, and its vault
anchor. The worksheet shows the primary block crop when the render and region are available.
For short near-miss tokens, the changed character must match a dangerous-substitution class
shared with the correction guard. An apparent mismatch can reflect shorthand in the index,
an intentional reuse of a symbol or acronym, or a partial recovery selection. Inspect the scan
and confirm only a recognition or mapping error.

**Confirm error** and **Reject flag** save advisory verdicts in `review/recognition-decisions.json`.
The recognition flags live in `review/queue.json`. The run's `metadata/processing_report.md` counts
raised, confirmed, rejected, and pending flags from the queue. To edit a reading, use the ordinary
OCR correction workflow after checking the scan. Rebuilding preserves decisions for identical
evidence. Accepting a taxonomy mapping while cross-checking calls for a queue rebuild so the
worksheet can derive flags from the newly accepted label.

### Printed typos and publisher errata

Reject a recognition flag when the scan confirms the flagged spelling or value. The verdict
persists across queue rebuilds, and the source reading remains citable. Bound errata appear as
their own section, where readers can follow uniquely resolved printed-page references back to
the amended pages. Keep a separately published errata sheet with its edition and publication
details and cite it alongside the original passage when using the corrected value. OCR
correction decisions are for readings verified against the scanned page.
[Stage 4 audit](../../records/0073-kn-ontology-extraction-stage-4-implementation-audit.md)

### Cross-check evidence and defaults

The check remains opt-in. On the handbook's release run it raised 4,012 flags; a seeded sample
of 33 read against the scan confirmed 9, every one a mapping defect (a locator into a page the
scan holds but the mapper cannot link, or a locator under the wrong heading) and none a
misreading. The dominant reason, an index term absent from its page, confirmed 1 in 18
([record 0063](../../records/0063-pdf-source-ontology-book-ontology-vault-review.md)).
Set `recognition_cross_check: true` in the recovery profile to start a run's
first queue with the check enabled. A queue build remembers its selection for subsequent builds.
`--no-cross-check` switches it off and keeps the verdict journal for later use. The
[task record](../../records/0045-pdf-source-ontology-book-ontology-recognition-cross-check.md)
reports the planted checks and the reviewed handbook sample.

## Silent misreadings

A word the primary reading gets wrong, with no second reading that disagrees and no confidence
below the cut, gets no marker and no queue row. MinerU, the release profile's reader, reports no
confidence. So its misreadings reach the vault and the corpus unmarked. No router for them ships.

Checked against the scan, MinerU misread 11 of 14,214 words on the 25 pilot pages
(0.8 per thousand). Seven were numbers: five index locators at a curved gutter, a folio, and an
equation number. Two local readers each read every MinerU block from its own upright crop:
RapidOCR 3.10.0 and Tesseract 5.5.0. They mostly miss the same words. The best rule flags a
number neither reader confirms. It caught 7 of the 11, but only 1 flag in 54 was real, at 15
flags per page. On a seeded 20-page sample of the rest of the book, none of 48 adjudicated
flags was real. A router ships only when at least 1 flag in 10 is real and it catches at least
half the errors. Qwen3-VL 8B, the strongest vision model the 8 GB host runs, adjudicating the
same flags blind, kept 147 of the 374 false ones (the bar is 54). The adjudicator a local reader
would need is the reopening condition in the
[closed-research register](../../future-research.md#book-silent-misreading-routing----routing-mineru-silent-misreadings-to-review).
The measurement and the per-class numbers are in
[record 0062](../../records/0062-scanned-book-recovery-book-silent-misreading-routing.md).
**What would overturn it:** a local reader or adjudicator that does not share MinerU's blind
spots, or a MinerU build that reports per-word confidence.

## Blank pages, unread regions, and failed pages

Coverage is the share of a page's ink that falls inside a recognition box. The boxes are the OCR,
formula, and table readings. When none of those readings was written, the ledger boxes stand in
for them. A layout box marks a window whose ink still has to fall inside one of those boxes.
Confidence is not an input. `account_page` in `src/book_ocr/recovery/review/spans/coverage.py` is the
check the queue, the vault, and validation all call.

A page with no ink and no blocks is `blank`. The manifest records it. The vault shows

```text
[!blank](source/book.pdf#page=4 "p0004")
```

The corpus token is `{{book-ocr-marker:blank:p0004:0-0}}`. The queue has no row for it, and a gold span
may cover the token.

A text column, or a layout box, is an unread region when less than half of its ink falls inside a
recognition box. The crop is the unread band in the rendered page's pixels, so a stretch of the
same column that was read stays outside it. The queue row is kind `unreadable` and reason
`omission`, and it carries that box. Neighbour blocks stay in the ledger and in both outputs. The
vault shows `[!unreadable]` and the crop. The corpus token is
`{{book-ocr-marker:omission:<region-id>:0-0}}`. A gold span that overlaps it is refused.

A page that has a failed stage, nothing still pending, and no resolved text is one queue row of
kind and reason `page-failed`. The vault shows `[!page-failed]` and, when the render exists, the
page crop. The corpus token is `{{book-ocr-marker:page-failed:<page-id>:0-0}}`. A gold span that
overlaps it is refused. `book-ocr structure` includes the page and gives it no lines.

On a finished run, validation refuses a missing queue with `missing-review-queue` and a queue that
has drifted from the ledger, or whose failed pages disagree, with `stale-review-queue`. A run
that has no page manifest keeps a missing or drifted queue as a warning.

## Contracts

The resolution families, each at `1.0.0` with no older form, live in
`src/book_ocr/contracts/resolve.py`. The queue, at `2.0.0`, and the manifest, at `1.0.0`, live in
`src/book_ocr/contracts/review.py`.

| Family | File |
| --- | --- |
| `book-ocr.correction-overlay` | `pages/<pNNNN>/overlay.json` |
| `book-ocr.resolved-page` | `pages/<pNNNN>/resolved.json` |
| `book-ocr.model-corrections` | `pages/<pNNNN>/corrections.json`, when a `correct` stage wrote it |
| `book-ocr.reviewer-decisions` | `review/decisions.json` |
| `book-ocr.review-queue` | `review/queue.json` |
| `book-ocr.quality-manifest` | `metadata/quality_manifest.json` |

## Evidence

**What ran.** On 2026-11-22, on the GeForce RTX 5050 laptop (8 GB). This pass did not use the
GPU. Resolution and the ledger rebuild are CPU work. Recognition was the RapidOCR 3.10.0 reading
already recorded on the [block ledger](block-ledger.md#evidence) page (PP-OCRv6 small, ONNX
Runtime, CPU), reused rather than repeated.

- **The rule.** `test_a_digit_span_stays_unresolved_on_the_primary_reading` leaves the digit
  unresolved on the primary reading and adopts the rest.
  `test_agreement_across_every_reading_resolves_and_a_majority_does_not` resolves only
  what every reading shares.
  `test_a_reviewer_edit_overrides_a_model_edit_on_the_same_span` lets the reviewer win.
  `test_a_second_engine_orphans_changed_blocks_and_keeps_the_rest` and
  `test_an_edit_does_not_follow_a_block_whose_id_moved` re-queue a changed block and refuse to
  apply the edit to another id. `test_a_new_reviewer_decision_changes_its_page_alone` re-runs that
  page and leaves the next page's resolved text and both ledgers byte-identical.
  `test_reuse_keeps_each_duplicate_page_its_own_block_ids` keeps each of two identical rasters its
  own block ids.
- **Handbook.** The same primary (`ocr`, `rapidocr`, `original`) on all 1,067 pages of the
  aerospace engineering handbook scan. Render and recognition were reused (1,067 pages each). The
  ledger stage ran, because its key now includes the PDF page, and wrote ledgers byte-identical
  to the recognition run on every page, including the 56 pairs of identical page images. Resolve
  then ran on all 1,067 pages. None failed. Wall time was 28 s. The ledger has 137,827 blocks.
  Each has one reading, so every block is the primary reading: 137,827 primary spans, no
  agreement, no unresolved span, no fallback, no empty reading, no applied edit, no orphan.
  Adopted text equals the primary reading on every block. PDF page 300 still has 109 blocks and
  the same running header the ledger page cites. Resuming the run cached all 4,268 page-stages
  and ran none.

What would overturn the handbook reading: a second engine that disagrees on a digit, a sign, a
decimal, or a symbol would leave that span unresolved and out of the adopted text. A ledger
rebuild that changes a block's region or its raw readings would orphan an overlay entry rather
than move it. A render whose long side is under 1000 pixels is the ledger page's caveat, not a
property of this rule. The task record is
[0010](../../records/0009-scanned-book-recovery-book-reading-resolution-and-correction-overlay.md).

**Review queue.** On 2026-11-23, on the RTX PRO 3000 Blackwell laptop (12 GB). RapidOCR 3.10.0
(PP-OCRv6 small) on its CPU route; this pass loaded no GPU model. The source is the same
1,067-page aerospace engineering handbook scan. Render was reused. This pass recognized PDF pages
1-15 and 290-299: 25 pages, 75 stages ran, 25 renders were reused, none failed. Wall time was
75 s, of which the OCR stage recorded 73 s.

The 25 pages hold 2,596 blocks. Every block is `body` and has one reading. There is no unresolved
span, no empty reading, and no missing confidence. On pages 1-15 the 1,481 scores have minimum
0.504, 10th percentile 0.91, and median 0.995. On pages 290-299 the 1,115 scores have minimum
0.503, 5th percentile 0.937, 10th percentile 0.964, and median 0.993. A cut of 0.5 queued none of
the 2,596 lines. The cut is 0.9. It queued 179 lines, 136 of the 1,481 and 43 of the 1,115. All
179 are `low-confidence`, each has a crop, and each keeps its line after the marker. The manifest
has 25 pages and 179 rows, and its counts match. Six pages have no row. PDF pages 3 and 7
contributed 38 and 36 of the rows. A second build left the queue file byte-identical.

A displayed relation on PDF page 299 scored 0.883, and a short decimal on PDF page 295 scored
0.840, so both are queued. A one-character mark on PDF page 3 scored 0.504. Italic prose sits in
the same low band. This engine never named a block `formula`, so the relation's marker is
`low-confidence`.

What would overturn the queue reading: a RapidOCR build whose scores sit on another scale, or a
second engine that disagrees on a digit, a sign, a decimal, or a symbol. That disagreement is an
unresolved span, which the cut does not create. A layout stage that names formula and table blocks
would change the marker kind of those lines. The task record is
[0011](../../records/0010-scanned-book-recovery-book-uncertainty-markers-and-review-queue.md).

**Page coverage.** On 2026-11-26, on host 15301-L-C-3078. This pass loaded no model. It accounted
a 25-page RapidOCR 3.10.0 slice of the aerospace engineering handbook scan, the same engine the
[block ledger](block-ledger.md#evidence) records, including PDF pages 131 and 135. 23 pages were
`read` and 2 were `omission`. PDF page 131 contributed two unread bands, covering about y
0.08-0.44 and y 0.59-0.89 of the render, so the read middle stayed out of the crops. PDF page 135
contributed two bands on the left column, about y 0.08-0.28 and y 0.64-0.90; the right column
stayed covered. `book-ocr review-queue` wrote those four bands as `unreadable` rows with reason
`omission` and printed `coverage read: 23`, `coverage omission: 2`. The same queue also held 458
`low-confidence` rows from the 0.9 routing cut. Those rows are the cut, not coverage.

What would overturn it: a column with ink and no recognition box marked `read`, or a column whose
boxes already cover at least half its ink marked `omission`. The planted gate is
`tests/recovery/test_region_accounting.py`. The task record is
[0022](../../records/0021-scanned-book-recovery-book-missing-region-accounting.md).

**Technical content.** On 2026-11-27, on host vola-ASUS-V16-V3607VH1 (ASUS V16), CPU only, no
model. A planted four-page scan is read by two scripted engines on the `formula` and `table`
stages and published through structure, the queue, the vault, the corpus, and validation inside
`make ci`. The same tests were run once against the code before this change.

| Case | Before | Now |
| --- | --- | --- |
| Formula index digit, sign, and index letter disagree | Raw `v_1 - v_i` printed as math in both outputs; two queue entries had no vault marker | Three open spans, three markers and tokens, the crop, no math; `E = mc^2 \tag{2-5}` agreed and printed |
| Primary shortened `0.05` and kept a `-` the other engine lacks | `0.5` adopted, the minus held | `.5` and `-` held: adopted `The burn lasts 0 s at x = 3.` |
| Table cell `35` against `36` | `Valve \| 35` published; the cell's queue entry had no marker | The marker sits in the cell; `Tank \| 1200` stays |
| Merged header against a blank | No dispute | No dispute; the HTML grid is published |
| Primary blank cell and omitted column | The two-column grid published | One marker for the table and the table crop |
| Captions `Table 2-1` against `Table 2-7` | `Table 2-1` printed | Whole table held open, no caption printed |
| Figure caption `Figure 12-3` against `12-8` | Asset `p0003_0008_figure_12`, caption attached; marker missing | No asset number, caption printed with its marker |
| A sentence opening `Figure 3-1 shows` beside an uncaptioned diagram | Inventoried as figure 3-1's caption; `^fig-3-1` on the sentence | Not inventoried; the diagram has no caption |
| Two unnumbered captions one gap away | Neither attached; the score linked the reading-order neighbour | Neither attached; the score credits neither |
| Formula only the other engine read | Fallback recorded; both outputs and the score used that reading | Unchanged |

Before the change, validation of that vault reported four `marker-queue-mismatch` findings and
four unreferenced crops. Now it reports none, and the queue holds 9 entries. A reviewer edit on
all three formula spans publishes `v_1 - v_k = \Delta v \tag{2-4}`. A rebuilt ledger then
orphans all three edits with `block_changed`, `v_k` is in neither output, and the open letter
span carries the refused decisions. The ledger bytes did not change across the queue, vault,
and corpus passes.

What would overturn it: an adopted character that a second reading contradicts on a digit, a
sign, a decimal, or a symbol; a grid or math printed for a block with an open span; a figure
number read across an open span; a vault marker without its queue entry, or the reverse. The
task record is
[0027](../../records/0026-scanned-book-recovery-book-technical-content-audit.md).

## Agent corrections outside the queue

`review-queue agent-edits RUN PROPOSAL` validates the source digest, attribution,
evidence, block anchor and raw slice against the ledger and resolution. The review lock
protects the whole batch. An identical replay adds nothing. A conflicting ID or overlapping
decision rejects the batch before writing. The original ledger stays intact.
`make agent-recheck` resumes the merge and republishes it after import. An edited HTML
table can override the stored caption with a leading plain-text caption element.
The regression cases in `tests/recovery/review/test_agent.py` and
`tests/recovery/test_technical_seams.py` exercise import and publication.
