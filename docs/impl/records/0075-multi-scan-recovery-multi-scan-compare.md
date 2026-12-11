# multi-scan-compare

## Work contract

```markdown
#### multi-scan-compare

An operator with two or more scans of one edition cannot tell which recovered result to use or
whether each scan holds pages the others lack.

- Serves: `multi-scan-recovery` -- [Multi-scan recovery](../design/spec.md#multi-scan-recovery)
- Agent status: CLEAR
- Dependencies: none.
- User-visible outcome: `book-ocr scan-compare` and `make compare-scan` align the results page by
  page and write a JSON record and a short Markdown report with per-scan statistics and one
  recommendation.
- Scope boundary: Page alignment by printed page and text, per-page quality readings, the
  record contract, and the report. Merging and approval are out of scope.
- Data and artifact paths: `src/book_ocr/recovery/multiscan/`, `src/book_ocr/contracts/multiscan.py`,
  `src/book_ocr/testing/multiscan.py`, and the report under the operator's `--out` directory.
- Execution path: `book-ocr scan-compare RESULT RESULT... --out DIR` over the synthetic edition.
- Acceptance gates: The synthetic edition keys every page to its planted slot, counts a repeat
  once, reports each scan's gap, recommends a merge naming the worn scan's contribution, and
  recommends the clean scan when it is complete; `make ci` passes.
- Documentation target: [Scanned book recovery](current/book-recovery.md).
```

## Implementation and decisions

`src/book_ocr/recovery/multiscan/` reads each run into page profiles, groups pages that show one
page of the edition (text first, then agreeing printed numbers, then place for short unnumbered
pages), sorts the groups into slots by the voted printed number, ranks each slot by a fixed order
of readings, and recommends `use` or `merge`. The `book-ocr.scan-comparison` contract and its
schema are new; `book-ocr scan-compare` and `make compare-scan` write the JSON record and a short
Markdown report. `src/book_ocr/testing/multiscan.py` generates the worn and clean scans, whose
page images carry a code the planted engine reads, so readings depend on the image alone.

Decisions:

- The first alignment keyed pages by folio first. On the synthetic clean scan, the structure
  fitted p. 9 onto the page that prints p. 10 at the scan's edge, so the result depended on input
  order. Text now decides identity and read folios outvote fitted ones; the order test pins it.
- Ties go to the scan with the fewest uncertain spans per content word, so a merge switches
  source only where a page reads better.
- The specification first said the comparison refuses scans that share little text. A supplement
  scan of missing pages shares none, so the comparison counts `shared_slots` and the
  recommendation flags a scan that shares less than half its pages instead. The specification
  boundary was amended in the same change.

## Acceptance evidence

Accepted on 2026-12-10.

- `.venv/bin/python -m pytest -q tests/recovery/multiscan/test_compare.py
  tests/recovery/multiscan/test_align.py tests/recovery/multiscan/test_rank.py`: passed. Every
  planted page lands in its slot, the repeat of pp. 3-4 is counted once, the clean scan lacks p. 9
  and the cover, the recommendation is `merge` with the worn scan supplying p. 9 and one
  unnumbered page, a complete clean scan is recommended alone, and either input order gives the
  same slots.
- `tests/cli/test_multiscan.py` covers `scan-compare` and the Make target's arguments.
- `make ci` passed on the resulting tree.

## Handoff

The real-scan comparison, merge, and approval of the two development scans is the open
`multi-scan-target-run` task. Plan counts before this work: 0 tasks; with the capability planned: 4
(3 CLEAR, 1 RUN NEEDED); after the three accepted tasks left the plan: 1 (RUN NEEDED). The
`multi-scan-recovery` registry row is `shipped`; current state is
[multi-scan recovery](../current/book-recovery/multi-scan.md).
