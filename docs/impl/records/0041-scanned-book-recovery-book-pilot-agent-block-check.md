# 0041 book-pilot-agent-block-check

## Work contract

```markdown
#### book-pilot-agent-block-check

Checking every block of 25 pilot pages against the scan by hand costs the reviewer tens of
minutes a page, most of it spent on order and fragments rather than on reading. The agent can make
the block-level check against the scan and leave the reviewer the continuous content to read.

- Serves: `scanned-book-recovery` -- [Scanned book recovery](../design/spec.md#scanned-book-recovery)
- Agent status: RUN NEEDED
- Dependencies: The frozen pilot in `samples/aerospace-engineering/pilot_pages.json`, the target
  scan under `$DATA_DIR/books/`, and saved readings of the pilot pages from two shortlisted engines
  on the GPU host, re-read on the GPU where their stage keys changed. The
  [flow reference format](current/book-recovery/quality-metrics.md#version-2-the-pages-flow), the
  [agent-check record](current/book-recovery/tool-selection.md#pilot-reference-review), and
  `book-ocr pilot-review agent-check` are in place. A first bundle drafted from MinerU Standard
  over the hybrid run's RGB renders and that run's Tesseract lines is in
  [record 0040](records/0040-scanned-book-recovery-book-pilot-flow-reference.md); Tesseract is the
  baseline lane's OCR, not a second shortlisted engine. The target scan is
  [development example data](../design/spec.md#boundary), so the agent session reads the pilot
  renders and crops.
- User-visible outcome: a review bundle in which every item on every pilot page carries an agent
  verdict per field -- text, LaTeX, table structure, figure box, caption link, flow position and
  joins, printed page number -- of confirmed, corrected with its scan evidence, or unsure with the
  reason. The reviewer reads a corrected continuous flow and sees which items the agent could not
  settle.
- Scope boundary: in scope -- page renders at native and zoomed resolution and per-item crops;
  characters compared with attention to the dangerous-substitution classes; LaTeX compared symbol
  by symbol and parsed; table rows, columns, spans, and cells; figure boxes that hold the whole
  illustration and its labels but not its caption; caption links; flow order, joins, and splits;
  the printed folio. Corrections are agent-check revisions, and a value the scan does not settle
  is an unsure verdict. Out of scope -- accepting a page, which stays the reviewer's; reading
  engine names or candidate scores; supplying a value the scan does not show; any page outside
  the pilot.
- Data and artifact paths: the review bundle under
  `$DATA_DIR/book-ocr/<run-id>/pilot/reference-review/` with its crops, and the task record, which
  holds counts and never page content.
- Execution path: prepare the blind bundle, check every item of every page against the scan in
  flow order and record its verdicts, validate the bundle, report counts per field and verdict,
  and hand the bundle to the reviewer.
- Acceptance gates: `make ci` green. Every item on all 25 pages has a verdict on every field that
  applies, every correction names its evidence region, the bundle validates, and the blind
  pre-draft still matches its prepared digest. The record reports corrections and unsure verdicts
  per field and page class. The reviewer's later edits to agent-confirmed fields are this check's
  measured error rate, which `book-pilot-reference-transcription` records.
- Documentation target: [Tool selection](current/book-recovery/tool-selection.md#pilot-reference-review).
```

## Implementation and decisions

Added `book-ocr pilot-review verify-agent-checks`. It verifies the supplied frozen selection
against the manifest, the exact pre-draft digest, each scan digest and its pixel dimensions, and
every saved agent check. Counts use the latest revision of each page and cover each applicable
field, including the flow disposition of retired items. The strict command exits 2 on missing
coverage. `--allow-incomplete` keeps validation active while reporting partial work.

The check writer requires a correction and scan region for tracked changes to the draft. That
includes changes to a printed folio, fragment membership, or relative flow order, and the
retirement of an item after a join or removal. Confirmed and corrected LaTeX must parse. The
formula parser now handles square-bracket groups and comma-separated arguments after a valid
bracketed covariance expression on the turned page exposed the gap.

The worksheet names each field's verdict and opens its evidence crop in place. Removed and
joined items have a collapsible list of their evidence. Earlier agent revisions and the blind
pre-draft remain available for the reviewer.

## Acceptance evidence

Status: **accepted** on 2026-11-30.

- Recognition used the frozen aerospace engineering handbook pilot from
  `samples/aerospace-engineering/pilot_pages.json`, seed 0. The primary reading was the saved
  MinerU Standard 4.2.3 run from 2026-11-29. Its `layout` ran on the GeForce RTX 5050 laptop GPU
  with 8 GB and driver 595.99.02. The current layout cache key and committed render, layout,
  and block files matched on all 25 pages. [Record 0040](0040-scanned-book-recovery-book-pilot-flow-reference.md)
- `make book-ocr` used a RapidOCR profile with RGB render, signals, classes, original-variant
  OCR, and blocks. RapidOCR 3.10.0 used PP-OCRv6 small detection and recognition on ONNX Runtime
  1.32.0, CPU. It reused render, signals, and classes on all 25 pages and completed OCR and
  blocks on all 25 with zero failures in 117 seconds between run start and end.
- `make book-ocr-pilot-prepare` used the saved MinerU run as `BOOK_PRIMARY` and the RapidOCR
  run as `BOOK_ALTERNATE`. It checked that the 25 source renders matched byte for byte. The
  agent used the blind draft and the 1241 x 1755 pixel renders, including rotated views of
  the three upside-down pages and zoomed crops for labels, table cells, and index references.
  Observed fixes included text from facing pages, broken paragraph and list seams, serialized
  span wrappers in the index, split formula continuations, swapped figure links, wrong
  equation numbers, missing table spans and bottom notes, and missing folios.
- `book-ocr pilot-review agent-check <bundle> <page-check.json>` saved 54 append-only revisions.
  The latest checks contain 389 current items and 502 retired source items. A retired source
  item has a corrected flow verdict and scan evidence for its removal or incorporation into
  another item.
- `book-ocr pilot-review verify-agent-checks <bundle> --pilot samples/aerospace-engineering/pilot_pages.json`
  exited 0 on the final bundle. It verified 1,344 field verdicts across 25 of 25 pages, with
  zero unchecked fields. All corrections carried in-bounds evidence. The pre-draft still
  matched its prepared digest and all 63 retained formulas passed the formula parser.
  `book-ocr pilot-review status <bundle>` showed 25 fully checked pages and zero human acceptances.
- The prepared pre-draft SHA-256 is
  `1c51b400dca0e9a7aec030e2c5ddbb3fb73c0bb559c7829f622f9afc2553a0c7`. The SHA-256 digest of the
  agent-check file map is `aec242af3125674f151f4d70e7550ae4ca5de1a37d9495ced0ac7c6ce0f15b52`.
- The headless Chrome 158 worksheet smoke test opened all 25 pages in flow view. Expanding a
  correction showed its scan crop. The page displayed confirmed fields, and the retired items
  were collapsed until needed.
- `make ci` and `make lint-md` passed on the final tree. The synthetic regressions exercise
  incomplete coverage, retired items, changed fields and order, invalid evidence, tampered
  revisions, scan dimensions, and bracketed formulas.

| Field | Confirmed | Corrected | Unsure |
| --- | ---: | ---: | ---: |
| Text | 243 | 76 | 2 |
| LaTeX | 30 | 31 | 2 |
| Table | 0 | 10 | 0 |
| Figure box | 12 | 4 | 1 |
| Caption link | 13 | 4 | 0 |
| Flow | 244 | 647 | 0 |
| Printed page | 15 | 10 | 0 |
| **Total** | **557** | **782** | **5** |

Each page-class cell gives corrected / unsure.

| Page class | Text | LaTeX | Table | Figure box | Caption link | Flow | Printed page |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Dense formulas | 12 / 1 | 24 / 2 | 0 / 0 | 0 / 0 | 0 / 0 | 102 / 0 | 0 / 0 |
| Grey background | 4 / 0 | 0 / 0 | 0 / 0 | 0 / 1 | 0 / 0 | 53 / 0 | 1 / 0 |
| Gutter corner | 2 / 0 | 0 / 0 | 1 / 0 | 1 / 0 | 1 / 0 | 37 / 0 | 1 / 0 |
| Labelled diagrams | 4 / 0 | 1 / 0 | 1 / 0 | 1 / 0 | 3 / 0 | 13 / 0 | 1 / 0 |
| Landscape | 20 / 0 | 0 / 0 | 2 / 0 | 0 / 0 | 0 / 0 | 47 / 0 | 2 / 0 |
| Large tables | 4 / 0 | 2 / 0 | 5 / 0 | 0 / 0 | 0 / 0 | 74 / 0 | 1 / 0 |
| Multi-column | 12 / 0 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 | 210 / 0 | 0 / 0 |
| Normal | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 | 8 / 0 | 0 / 0 |
| Severe curvature | 4 / 1 | 2 / 0 | 0 / 0 | 0 / 0 | 0 / 0 | 35 / 0 | 2 / 0 |
| Small footnotes | 14 / 0 | 2 / 0 | 1 / 0 | 2 / 0 | 0 / 0 | 68 / 0 | 2 / 0 |

The unsure readings are the overlapping figure and caption at PDF 638, curvature at PDF 765,
and three ambiguous glyphs in the formula appendix at PDF 977 and 979. The full coverage check
establishes that the reviewer has a verdict for each field. A changed scan or pre-draft digest
invalidates that handoff. The reviewer's subsequent edits and seeded block sample measure
confirmed-field accuracy and can trigger another check.

## Handoff

- Before: 20 tasks (agent lane 14, human lane 6; CLEAR=13, HUMAN-GATED=6, RUN NEEDED=1).
- After: 19 tasks (agent lane 13, human lane 6; CLEAR=13, HUMAN-GATED=6).
- `book-pilot-reference-transcription` can start the independent read, 30-item seeded sample,
  and per-page acceptance on the checked draft. It owns the confirmed-field error rate and
  subsequent frozen comparison. The `scanned-book-recovery` capability remains planned until
  its release gates pass.
