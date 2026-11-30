# 0040 book-pilot-flow-reference

## Work contract

```markdown
#### book-pilot-flow-reference

The pilot reference is a per-page list of blocks, each with its own reading order. A reviewer
fixes order by renumbering micro-blocks, the score cannot tell a wrong order from a paragraph
split into pieces, and the worksheet shows one page beside its scan but never the content as a
reader meets it.

- Serves: `scanned-book-recovery` -- [Scanned book recovery](../design/spec.md#scanned-book-recovery)
- Agent status: CLEAR
- Dependencies: The [reference format](current/book-recovery/quality-metrics.md#reference-transcription),
  the [pilot worksheet](current/book-recovery/tool-selection.md#pilot-reference-review), and the
  [flow builder](current/book-recovery/structure-and-rendering.md#logical-content-flow).
- User-visible outcome: the reference records each page's flow -- ordered items, each with its
  kind, text, LaTeX or table, caption link, and the regions of the fragments it joins. The
  pre-draft is built through the flow builder from the blind merge. The worksheet gains a flow
  view: the whole pilot as one continuous document with page breaks, each item opening its scan
  crop, with move, split, join, edit, and per-page accept. The side-by-side page view stays for
  block-level fixes. The scorer reports flow-order agreement and counts wrongly split and wrongly
  joined passages apart.
- Scope boundary: in scope -- a versioned reference format whose reader still loads the current
  one; the flow pre-draft; the flow view and its revisions; the flow metrics; and the
  agent-check record the next task writes, with a verdict per item and field kept apart from the
  pre-draft and the reviewer's revisions. Character and word error, formula fidelity, table
  similarity, figure overlap, caption association, and the printed page keep their definitions.
  Out of scope -- engine names in the draft, a remote service, and committing any page content.
- Data and artifact paths: `src/book_ocr/pilot_review/`, `src/book_ocr/metrics/`,
  `src/book_ocr/contracts/pilot_review.py` with regenerated `schemas/`, synthetic fixtures in
  `src/book_ocr/testing/`, and `tests/recovery/`.
- Execution path: prepare a synthetic pilot from two planted engines, edit it in the flow view
  through the worksheet server, finalize, and score lanes with a planted split, a planted join,
  and a planted swap.
- Acceptance gates: `make ci` green. The pre-draft of the planted pages splits no passage the flow
  builder joins; each planted split, join, and swap lands in its own count; a current-format
  reference scores unchanged; the blind pre-draft, the agent-check record, and every reviewer
  revision stay separately recoverable; finalization binds each acceptance to the source and
  reference bytes.
- Documentation target: [Quality metrics](current/book-recovery/quality-metrics.md) and
  [Tool selection](current/book-recovery/tool-selection.md#pilot-reference-review).
```

## Implementation and decisions

**Reference format.** A version 2 page (`"reference_version": 2`,
`src/book_ocr/metrics/reference_flow.py`) records ordered items, each with an id, a flow-builder
kind, and the blocks it joins; reading order is item order, then fragment order. A formula,
table, or figure item holds exactly one block of its kind beside caption lines, and no other item
holds one. `parse_reference_page` flattens a version 2 page into the version 1 `RefPage` every
existing metric reads and keeps the items as `RefPage.flow`; a version 1 page loads exactly as
before, and one carrying a non-null `flow` is refused. The region and table rows moved to
`reference_parts.py` so both versions share them without an import cycle.

**Pre-draft.** `flow_order` now returns the flow builder's items, and `prepare` writes each page
as a version 2 page. The "One passage with ..." note is gone: the item shows the join. The
one-page flow adapter moved to `src/book_ocr/flow/page.py`, which imports the render grammar
lazily because the render package imports the metrics, which now score through it. Building the
synthetic pilot exposed a defect: the merge took its order from `ledger.reading.arrange`, whose
two-column model reads a third column's middle as a span, so the pre-draft of the three-column
planted page split epsilon and theta. The usage guide already said the pre-draft takes its order
from the layout reading; `merge._layout_order` now keeps the layout engine's region order, with
each unowned line behind the region `arrange` placed it after. The two-column paragraph pipeline
test keeps its exact order.

**Flow metrics.** `src/book_ocr/metrics/flow_score.py` reads the lane's page through the same
builder, assigns each lane block to the reference block covering at least half its area (assets
by kind, text to text), and reports flow-order agreement over reference items ranked at their
first lane item (ties skipped, so a join is not also an order error), wrongly split passages
(a reference passage or list in more than one lane item), and wrongly joined passages (a lane
item holding more than one reference passage or list). The fields default to
`not_applicable`/null, so a version 1 reference's existing metrics and printed lines are
unchanged. Against a version 2 reference, reading order is the flow, which the specification
names as the book's logical flow, so character error and reading-order agreement read the flow
order with their definitions unchanged.

**Worksheet.** `flow.js` adds the flow view: every page in one document with page breaks, item
kind, Up, Down, Join next, Split here, in-place text, LaTeX, and table edits, a scan crop per
fragment (CSS background of the scan, no server cropping, turned with the page), pre-draft
notes, agent verdicts, the printed page, and Save and Accept per page on the existing revision
history. The page view reads version 2 pages: order controls are off there, a block given an
asset kind moves into its own item, and an added block opens a new item.

**Agent check and acceptance.** New family `book-ocr.pilot-agent-check` 1.0.0: the page id, the
pre-draft file's SHA-256, checker, time, the checked page, and one verdict per (item, field) --
`confirmed`, `corrected` with an evidence region, or `unsure` with a reason. Checks append under
`agent-check/<page>/`; the latest starts the reviewer's draft until the reviewer saves, and
`?version=agent` and the history menu reopen it. `book-ocr pilot-review agent-check` records one,
and `status` reports coverage. `book-ocr.pilot-acceptance` moved to 1.1.0: each page names the
agent check it carried, and the record carries the digest of every check file. Finalization
moved to `pilot_review/publish.py` and re-validates every check. No pilot bundle or acceptance
record existed before this change, so nothing written under 1.0.0 needs reading.

**Real-data support.** `prepare` takes `--primary-engine` and `--alternate-engine`
(`BOOK_PRIMARY_ENGINE`, `BOOK_ALTERNATE_ENGINE`) to read one engine from a ledger that holds
several, such as a hybrid run's `tesseract` lines beside its `pdf-visual` figure boxes.

**Found on the target scan.** Preparing and scoring the real bundle exposed four more defects,
each fixed with a regression test:

- Lines only the Tesseract reading has -- stray marks at the scan's top edge, figure and table
  label lines, edge specks -- entered the column foot, head, and alignment tests and blocked 5
  column turns the MinerU regions support (PDF 102, 258, 426, 638, 845). `flow_order` now builds
  the flow over the layout regions alone and places each unowned line as its own item behind the
  region the merge put it after, with `flow.page.lone_kind` reading its kind beside the page's
  figures and tables (a caption line bound to a table stays a caption).
- The pre-draft and the scorer did not know a page was turned. `page_flow` takes `turned`; the
  pre-draft reads it from the frozen pilot's signals and the scorer from the run's signals record
  (`PageSubmission.turned`), the file the vault reads.
- On the upside-down PDF 131 a finished region ending `par-` ran into the unrelated block below it
  in the scan's frame. In the shared builder (`flow/lines.py`), a finished region on a turned page
  now ends its run at a trailing hyphen. Re-rendering the MinerU run moves its vault from 15,813 to
  15,822 flow items with joins, moves, flags, and validation unchanged; the hybrid vault is
  unchanged.
- Scoring a real page ran the host out of memory, which ended the previous session:
  `metrics/align.alignment` built the full grid as Python lists of integers, several GB for a page
  of several thousand characters (149 MB already at 2,000 x 2,000). It now records each cell's
  backtrace step in a byte and keeps two cost rows, trims a common suffix, and returns the same
  script; `edit_distance` trims a common prefix and suffix. This predates the task but blocked any
  real pilot score, including the later comparison.

## Acceptance evidence

Status: **accepted** on 2026-11-29.

- `make ci`: green on the final tree. `make quality` (coverage 90.77 percent,
  Markdown lint, package build) green before the real-run fixes; `make lint-md` green after.
- Planted pages, `tests/recovery/test_pilot_flow_reference.py` on the
  [synthetic flow pilot](../../../src/book_ocr/testing/flow_pilot.py) (two planted engines, CPU):
  - the pre-draft of each of the three pages equals the planted true flow item for item, so it
    splits no passage the flow builder joins, and holds no engine name;
  - against the true flow the clean layout lane scores flow-order 1, 0 splits, 0 joins on every
    page; the capital-tail lane 1 split on page 1 only; the lowercase-eta lane 1 join on page 2
    only; the bottom-first lane flow-order 0 on page 3 with no split or join;
  - the fixture page written as one item per block scores the same as the version 1 page on every
    existing metric, on a structured and a text-only lane, and a version 1 page carrying a flow
    is refused;
  - through the worksheet handler: an agent check recorded and served (`?version=agent`, status
    coverage), a moved item saved as revision 1, acceptance as revision 2, finalization to an
    acceptance record 1.1.0 whose page digests match the files and whose `agent_check_sha256` and
    per-page `agent_check` are set; the pre-draft digest, the agent check, and both revisions read
    back apart; checks on another draft, on an inapplicable field, with evidence outside the scan,
    or missing evidence or reason are refused;
  - `book-ocr pilot-review agent-check` and `status` report coverage; a stray unowned line leaves a
    column turn joined; a turned page joins nothing in the draft or the score.
- Flow view in a browser: headless Chrome 158 driven over the DevTools protocol against the served
  synthetic bundle. The flow view listed 9, 5, and 2 items on the three pages with 25 scan crops;
  Join next then Save page wrote revision 1 with one item of two fragments; Split here, Down, Up,
  and Accept page wrote revision 2 accepted with the two items back in order; Open page view
  returned to 15 blocks. In the page view, turning alpha's second fragment into a table moved it
  into a table item of its own and saved. No console error.
- Target scan, 2026-11-29, GeForce RTX 5050 laptop GPU (8 GB, driver 595.99.02): MinerU Standard
  4.2.3 on the 25 frozen pilot pages, `layout` on the GPU under the per-call GPU watch (no call
  refused), 5 min 14 s wall, 1.2 GB peak RSS; `render` and `signals` reused from the current hybrid
  run (RGB), `classes` and `blocks` on the CPU. `pilot-review prepare` with that hybrid run's
  `--alternate-engine tesseract`: 3.2 s, 0.6 GB. Pre-draft: 25 pages, 1,092 items over 1,119
  blocks; 5 passages joined, all column turns, every seam mid-sentence into lowercase; 5 lists; 2
  moves; 3 join and 3 placement flags; 13 formulas awaiting parseable LaTeX (the scorer refuses the
  unreviewed draft as a reference until they parse); 649 unowned lines as flagged items.
- Diagnostic score against the unreviewed pre-draft (CPU, 336 s, 0.87 GB peak): MinerU alone,
  0 splits, flow-order 1.0 on 25 of 25 pages, 13 joins (8 on turned PDF 131, 3 on 977, 2 on 979);
  Tesseract alone, 62 splits, 65 joins, mean flow-order 0.970 (minimum 0.738). The scan crops of
  977 and 979 show the pre-draft right there, and those of 131 show paragraphs MinerU cut into
  line-sized regions that the pre-draft keeps apart: the agent check joins them in the flow view.
  These are not quality measurements: the pre-draft is unreviewed.
- Vaults after the builder change: MinerU 15,822 items, 681 joins, 262 moved, 106 flagged, 0
  findings and 4 warnings; hybrid 55,200 items, unchanged.
- The bundle, the MinerU pilot run, the re-rendered vaults, logs, and counts stay under
  `$DATA_DIR/book-ocr/` on the GPU host; nothing from the scan is committed.

## Handoff

- `book-pilot-agent-block-check` (RUN NEEDED) is now startable: the flow format, the agent-check
  record and command, and a first target-scan bundle exist. Its second reading here is the
  baseline lane's Tesseract, not a second shortlisted engine, and only MinerU of the shortlist is
  installed on this host; the task decides whether that suffices or re-reads with another
  engine. PDF 131's line-sized regions and the 649 unowned lines are the first things the check
  meets.
- `book-pilot-reference-transcription` reports the reviewer's edits to agent-confirmed fields;
  nothing here computes that diff yet.
- Before: 21 tasks (agent lane 15, human lane 6; CLEAR=14, HUMAN-GATED=6, RUN NEEDED=1).
- After: 20 tasks (agent lane 14, human lane 6; CLEAR=13, HUMAN-GATED=6, RUN NEEDED=1).
  `book-pilot-agent-block-check` lost its `Requires` and is the priority agent task.
  `scanned-book-recovery` stays `planned`.
