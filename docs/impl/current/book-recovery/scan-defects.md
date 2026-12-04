# Scan and Book Defects

A scan can hold pages twice, lack pages, hold them out of order, or show a page nobody can read;
the printed book can misnumber its own pages or misprint its contents. The vault delivers the
best reading the scan allows and says plainly, at the point a reader meets it, what is wrong.
It never drops, reorders, or silently repairs a page, and a defect never looks like a recovery
uncertainty: there is nothing to decide about the transcription, so a defect is an Obsidian
callout, not a review marker.

## Principles

- **Keep, then tell.** A duplicate stays where the scan has it; missing pages stay missing.
  The note says what happened and links the right copy or the place the book continues.
- **Book page first.** Every line names pages as `p. 501 (PDF 552)`, so a reader holding the
  printed book can follow it (see [page labels](structure-and-rendering.md#what-a-reader-opens)).
- **Say what to do.** Each line ends with the action: read the first copy, continue at a page,
  read by printed number, or check the scan.
- **Warn or inform.** A defect that loses or misplaces content is a `> [!warning]` callout; a
  blank or turned page, which loses nothing, is a `> [!info]` callout.
- **One place for the whole picture.** `05_Pages.md` opens with a `Scan condition` summary, gives
  every page a condition cell, and inserts a row for each run of printed pages the scan lacks.
- **Conservative.** A detector reports only what the run's own evidence shows. A measurement
  (darkness, size) is worded "may"; a fact (the same text twice, a printed number never seen)
  is stated.

## Detected today

`src/book_ocr/render/scan_defects.py` and `sequence_defects.py` find these at render time;
`src/book_ocr/render/defect_notes.py` words them. Tests: `tests/recovery/test_scan_defects.py`.

| Defect | Evidence | What the reader sees |
| --- | --- | --- |
| Duplicate page or run | Word 5-grams of the page's recovered text overlap an earlier page's by at least 0.8 (pages of 40 words or more) | On each copy: `pp. 494-526 (PDF 545-577) repeat pp. 494-526 (PDF 511-543): the scan holds these pages twice. The first copy starts at <link>`. On the first copy: `... appear again at ...: this is the first copy` |
| Missing printed pages | An arabic folio jumps forward over numbers no page of the scan carries | Before the gap: `After p. 526 (PDF 577), printed pp. 527-565 are not in the scan. The book continues at <link>`. After it: `... so text running across this point is broken`. Pages gets a `not in the scan` row |
| Printed numbers skipped, no page lost | A folio gap with no scan page between its two sides, no contents entry inside it, and text that runs on across it (a hyphen, or no sentence end and a lowercase start) | Info: `Printed numbers jump from p. 10 (PDF 2) to p. 20 (PDF 3), but the text runs on across the jump and the contents lists nothing on pp. 11-19: the printer skipped these numbers, and no page seems to be lost`. Pages gets a `skipped numbers` row |
| Chapter in missing pages | A contents chapter with no heading whose printed page falls in a gap | `Chapter 18 ..., which the contents lists from p. 527, falls in those missing pages: the vault has none of it` |
| Chapter heading not recognized | A contents chapter with no heading whose printed page is in the scan | On that page: `The contents lists chapter 16 ... from p. 455, which is p. 455 (PDF 472), but its heading was not recognized ...: its notes are named after the part before it` |
| Out-of-order page | An arabic folio runs backward on a page that is not a duplicate | `p. 6 (PDF 4) follows p. 9 (PDF 3) in the scan: the pages are out of order here` |
| Repeated printed number | Two neighbouring pages carry one folio with different text | `... carries the same printed number as ... with different text: a printing error or a misread number` |
| Heading out of the book's section order | A numbered heading outside the longest increasing run of section numbers in scan order; duplicate pages and pages already out of order are left out | `Heading 30.3 ... on p. 937 (PDF 950) is out of the book's section order: in the scan it comes after 29.5 and before 30.1. Either this page is out of place, or the heading was read from a chapter outline or a table. The notes from here to the next heading may be filed under the wrong section`. Headings on one page share a line; Pages lists them all in one line |
| Blank page | The coverage account found no ink and no block | Info: `p. x (PDF n) is blank in the scan` |
| Dark page | At least 85% of the render is darker than 64 of 255 | `... is almost entirely dark in the scan (93% of it): its text may be lost. Check the scan` |
| Partial page | The render's area is under 0.6 of the book's median page | `... is smaller than the book's other pages (w x h against W x H px): the scan may hold only part of it` |
| Turned page | The page signals turned the page upright before reading | Info: `... is turned in the scan (printed sideways or scanned upside down); it was read upright` |

Swapped pages are out of order, not missing: a gap names only numbers that no page carries.
Roman front matter is not checked for gaps. A gap stays `missing` unless all three signs that
nothing is lost hold: telling a reader pages exist that do not is the worse mistake.

A heading out of order is rarely a misplaced page. On the target book most were a chapter's
opening outline (`17.1`, `17.3`, `17.4` listed on its first page) or numbered table rows (a
cost model's `7.1`-`7.3` inside chapter 11) that recognition took for headings. The structure now
keeps both out of the hierarchy
([how a node is earned](structure-and-rendering.md#how-a-node-is-earned)), and anchors a contents
chapter whose heading recognition missed on the page of its printed number, so the two marks below
are left for what those rules cannot settle. The wording still names both causes because the scan
alone does not tell them apart; either way the note's place in the hierarchy may be wrong, and
that is what the reader needs to know.

The target book's full run, re-rendered on 2026-12-03, found 56 duplicate pages in two runs
(PDF 544-577 repeat PDF 510-543; PDF 1046-1067 repeat PDF 100-121), one gap (printed 527-565),
chapter 18 inside it, four chapters whose heading was not recognized (16, 20, 22, 28), 26
headings out of section order on 13 pages, and 18 turned pages (PDF 126-143, tables printed
sideways). The one gap stays `missing`: the contents lists chapter 18 in it. It finds no
skipped numbers and no dark or partial page; every render is 1241 x 1755 px. After the
structure rebuild of 2026-12-04 ([record 0060](../../records/0060-scanned-book-recovery-book-chapter-heading-recovery.md))
the same vault reports no chapter heading not recognized and no heading out of section order;
the duplicates, the gap with chapter 18, and the turned pages are unchanged. A detector change or
a book with dark or cropped pages would change these counts.

## Designed, not yet detected

Each case below has a planned detection and the same presentation. None is promised until it
has a test and a measured run.

| Defect | Planned evidence | Planned message |
| --- | --- | --- |
| Two book pages in one scan image (a spread) | Two page-number blocks, or a render about twice the median width | `PDF n holds two book pages, p. a and p. b`; both folios label the page |
| Cut page edge | Text lines or the folio touch the render border on the outer side | `The outer edge of ... is cut in the scan: words at the line ends may be missing` |
| Hard-to-read page (blur, low contrast, bleed-through) | The page signals `blur`, `contrast`, `bleed`, once calibrated against pilot error rates | `... is hard to read in the scan; its recovered text is less certain`, tied to the review queue |
| Foreign insert | A run whose running header and vocabulary match neither neighbour | `PDF a-b may come from another book or edition` |
| Reference into missing pages | A printed page citation whose page is in a gap | The citation stays plain with `(p. 540 is not in the scan)`, not an unresolved link |
| Defects in the corpus projection and the knowledge package | The findings above, as a record | The plan task `book-package-scan-defects` amends the specification first: the projection repeats a duplicate's text today and says nothing of gaps |
