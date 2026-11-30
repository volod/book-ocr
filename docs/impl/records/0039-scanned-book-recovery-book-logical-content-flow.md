# 0039 book-logical-content-flow

## Work contract

```markdown
#### book-logical-content-flow

On multi-column pages with tables, figures, and boxed asides, recognized blocks arrive as
micro-blocks in page geometry. The vault joins body lines into paragraphs and stitches a word
broken at a column edge, but a paragraph that a figure, a table, or an aside interrupts stays
split, and a table or figure sits where it was printed rather than beside the passage that cites
it. The pilot pre-draft uses none of these joins, so its reviewer reorders fragments by hand.

- Serves: `scanned-book-recovery` -- [Scanned book recovery](../design/spec.md#scanned-book-recovery)
- Agent status: CLEAR
- Dependencies: The paragraph and column joins in `src/book_ocr/render/join.py`, the ledger's
  [reading order](current/book-recovery/block-ledger.md#reading-order-and-paragraph-boundaries),
  the printed-reference grammar of [structure](current/book-recovery/structure-and-rendering.md),
  and synthetic pages that plant each failure shape.
- User-visible outcome: one flow builder turns a run's resolved blocks into ordered flow items --
  passages, headings, lists, formulas, tables, and figures with their captions -- and the vault,
  the corpus, and the pilot pre-draft all read it. A passage reads as one paragraph across
  columns, pages, and interruptions, and a table or figure follows the passage that first cites
  it.
- Scope boundary: in scope -- moving the existing joins into the builder; joining a paragraph
  across an interrupting figure, table, or aside and across a page; an aside, footnote, or
  sidebar as its own item after the passage it interrupts; placement of tables, figures, and
  numbered formulas after their first citation on the same or a preceding page; an uncited asset
  beside its passage; a flagged separate item where a join or placement is uncertain; every item
  listing its fragments' block ids, pages, and regions. Out of scope -- reproducing page layout or
  picture placement, a new recognition engine or layout model, and rewriting any text.
- Data and artifact paths: `src/book_ocr/flow/`, `src/book_ocr/render/`, `src/book_ocr/project/`,
  synthetic pages in `src/book_ocr/testing/`, `tests/recovery/`, and re-renders under
  `$DATA_DIR/book-ocr/<run-id>/`.
- Execution path: plant two- and three-column pages with a paragraph broken by a figure, a table,
  an aside, a column, and a page; a table cited before it is printed and one cited after; an
  uncited figure; and an ambiguous join. Build the flow, render, project, and resume. Then
  re-render the hybrid and MinerU runs of the target scan and count the joins and moved assets.
- Acceptance gates: `make ci` green. On the planted pages every passage is one item matching its
  planted text, every cited table and figure follows its citing passage, the uncited figure stays
  beside its passage, and the ambiguous join stays a flagged separate item. Every fragment keeps
  its page link and region in the vault and the citation sidecar, the corpus still cites a page
  for every character, and a re-render after resume is byte-identical. On the target scan, report
  passages joined across columns and pages and assets moved to a citation, and check a seeded
  sample of joins and moves against the scan; one the scan contradicts keeps the task open.
- Documentation target: [Structure and the reading vault](current/book-recovery/structure-and-rendering.md)
  and [Corpus projection](current/book-recovery/corpus-projection.md).
```

## Implementation and decisions

One flow builder, `src/book_ocr/flow/`, turns blocks in reading order into ordered items --
passages, headings, lists, formulas, tables, and figures with their captions -- and names each
item's blocks without rewriting text. The vault and the corpus read it through
`render/flow_units.py` inside `pack_span`, so a joined passage is one paragraph in both and
the corpus keeps one citation fragment per block. The pilot pre-draft reads it through
`pilot_review/flow_order.py`: blocks are reordered by flow and each fragment's note names the
others, because the current reference format holds one block per region.
`metadata/flow.json` records every item's kind, note, joins, move, flags, and fragments
(block id, PDF page, region). The rules are in
[logical content flow](../current/book-recovery/structure-and-rendering.md#logical-content-flow).

Decisions:

- The line joins and the column-edge stitch of `render/join.py` moved into `flow/lines.py` and
  `flow/joins.py`; `render/join.py` is gone. A whole-passage join replaces the word stitch, so
  the corpus carries the joined word too.
- `COLUMN_BREAK`, `INDENT_FRACTION`, `LINE_STEP_BREAK`, and `FURNITURE_ROLES` moved to
  `flow/constants.py` (render re-exports `FURNITURE_ROLES`): `flow` must not import `render`.
- The flow is built per section span, so it never crosses a heading; an asset moves only within
  its span.
- Flags are not new vault markers, so the `markers` export contract is unchanged. They live in
  `metadata/flow.json`, the render log, and the pilot notes.
- A table pairs with a neighbouring caption that names a table, as a figure already did, and
  the pair renders the table with its own Markdown or HTML.
- A layout-only run sets no `paragraph` flag, so consecutive paragraph regions were merged by the
  line step (the old renderer did this too). Region pages are now read from a text-per-area
  score: 0 of 1,067 hybrid pages and 1,013 of 1,040 MinerU pages.
- **Joins need paragraph regions on both sides.** Seven sampling rounds on the hybrid run kept
  finding continuations made of figure labels, table cells, captions, and garbled column heads
  that its Tesseract lines carry; neither geometry, wording, nor the review queue (73,946
  low-confidence entries, good seams included) told them apart. Following the specification's
  rule that a join the evidence does not support stays separate and is flagged, a turn on a
  page of OCR lines is a `join-unclear` flag. The cost: the line-engine route no longer joins
  a broken word across a column (the old stitch of PDF 19's `neces-sary`); the flag points the
  reviewer to it.
- The hybrid profile now runs `signals`, so its 18 upside-down pages are known
  (`BookLoad.turned`); a turned page takes no join or move. `hybrid` does not read `signals`,
  so every hybrid cache key held.
- Fifteen further rules came from scan findings; each has a test in
  `tests/recovery/test_logical_flow.py`. A same-row "gutter split" exemption was added and then
  removed: it joined two columns' lines on one row. The planted page in
  `tests/recovery/_planted_page.py` modelled that geometry; its hyphen stays apart now.

## Acceptance evidence

Status: **accepted** on 2026-11-29.

- `make ci`: green on the final tree, 556 tests (format, lint, typing, tests, complexity, shell
  lint, documentation links, spec-plan integrity, contracts). `make lint-md` green.
- Planted pages (`src/book_ocr/testing/flow_pages.py`, `tests/recovery/test_logical_flow_run.py`):
  two-, three-, and one-column pages through `run`, `structure`, `render`, `project`, and
  `resume`. Every passage is one item matching its planted text; Table 1-1 (cited after it is
  printed) and Table 1-2 (cited on the page before) follow their citing passages; the uncited
  Figure 1-2 stays between its passages; the Zeta/Eta join stays a flagged separate item; every
  fragment keeps its page anchor and region in `flow.json` and the citation sidecar; corpus page
  spans partition every document; a re-render and a re-projection after resume are
  byte-identical. A page marked upside down in `signals` takes no join or move.
- Target scan, 2026-11-29, GeForce RTX 5050 laptop host; render and projection on the CPU. The
  hybrid run with `signals` reused every other stage and took 9 min 30 s.

| Run | Flow items | Joins column / page / interruption | Moved | Flagged | Validation |
| --- | --- | --- | --- | --- | --- |
| MinerU Standard (layout only) | 15,813 | 382 / 222 / 77 | 262 | 106 | 0 findings |
| Hybrid with `signals` | 55,200 | 0 / 0 / 0 | 21 | 181 | 0 findings |

  A second MinerU render wrote the same `flow.json` and content notes.
- Seeded scan check, 10 joins and 10 moves per run per round, seams read and crops viewed. Each
  round's findings were fixed before the next seed was drawn:

| Seed | Contradicted | Fixed by |
| --- | --- | --- |
| 20261129 | MinerU: numbered list items joined; colon-led formula moved. Hybrid: join over an unread line; diagram labels; table junk; colon-led footer | enumerator tail, colon binding, unread ink, column foot and head, index-line pattern |
| 20261130 | MinerU: upside-down pages joined; footer echo read as a citation. Hybrid: 9 of 10 joins on noise | turned pages, echo stripping, prose seams, edge specks |
| 20261201 | Hybrid: the other column's same-row line (2); table and chart lines | same-row exemption removed, specks as furniture, hyphen rise |
| 20261202 | Hybrid: same-row hyphen tails (2); cut letter; upside-down p141; misread footnotes (2) | rise of ten lines, cut letter, footnote between, list heads |
| 20261203 | Hybrid: 6 of 10 joins (captions and table rows, figure text, upside-down page) | `signals` in the hybrid profile; captions and labels |
| 20261204-06 | Hybrid: joins into a garbled heading, caption lines, figure text at column heads | heading-number tail, caption lines, column alignment, then regions required |
| 20261207 | none: MinerU 10/10 joins, 10/10 moves; hybrid 0 joins, 10/10 moves | -- |

## Handoff

No remaining work in this task. The hybrid route's column and page turns are review flags;
the reviewer resolves them, and a recognition-side fix (line OCR that keeps figure and table
text out of body lines) would let them join again. `book-pilot-flow-reference` is now startable.

Counts from `make plan-status`: before 22 tasks (agent 16, human 6; CLEAR=15, HUMAN-GATED=6,
RUN NEEDED=1). After 21 tasks (agent 15, human 6; CLEAR=14, HUMAN-GATED=6, RUN NEEDED=1).
`book-logical-content-flow` left the plan and the `Requires` field of
`book-pilot-flow-reference`. `scanned-book-recovery` stays `planned`: its other tasks remain.
