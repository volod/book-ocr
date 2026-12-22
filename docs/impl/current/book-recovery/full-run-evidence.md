# Book recovery: full-run rehearsal

The registry's full-run clauses are rehearsed on generated books before handbook publication.
The rehearsals check whether recovery and publication agree on page coordinates, block IDs,
anchors, and cache keys. A diagnostic on the target scan also exercises rendering and provenance.
The pilot measures recognition quality.

The contract is the full-run sentence of
[scanned book recovery](../../../design/spec.md#scanned-book-recovery). The task records cover
the [eleven-page rehearsal](https://github.com/volod/book-ocr/blob/v2.0.0/docs/impl/records/0027-scanned-book-recovery-book-synthetic-book-end-to-end.md)
and the [publication audit](https://github.com/volod/book-ocr/blob/v2.0.0/docs/impl/records/0028-scanned-book-recovery-book-publication-and-resume-audit.md).
The [target-run record](https://github.com/volod/book-ocr/blob/v2.0.0/docs/impl/records/0029-scanned-book-recovery-book-full-run-on-the-target-scan.md)
tracks the provisional handbook profile and its acceptance gates.

## Where it lives

| Module | Owns |
| --- | --- |
| `src/book_ocr/testing/synthetic_pages.py` | The eleven-page scan: pixels and the text the engines return |
| `src/book_ocr/testing/synthetic_book.py` | The fake engines, the planted kill, and the run start |
| `tests/recovery/test_synthetic_book.py` | The seam runner. A failure names the stage whose output the next stage could not use |
| `tests/helpers/synthetic_publish.py` | The vault, the projection, the export contracts a consumer reads, and the reviewer revision |
| `tests/recovery/publication_fixture.py` | The 64-page extension, command driver, and decoded-image measurement |
| `tests/recovery/test_publication_audit.py` | Interruption and retry, fallback pixels, a repeated folio, and a retrieval hit traced to its page region |
| `tests/recovery/test_publication_edges.py` | Rollback on filesystems without directory exchange and exact projection of split paragraphs |

The run itself is the [book-ocr runner](pipeline-and-resume.md#where-it-lives). Correction stays
off: the open digit is a disagreement between two engines, not a model edit
([technical content](uncertainty-and-review.md#technical-content)). The vault check is
[vault validation](structure-and-rendering.md#vault-validation). The projection is
[corpus projection](corpus-projection.md).

## The generated book

Eleven pages, 420 by 540. Printed numbers start at 10 on PDF page 3, so the offset is 7, and PDF
page 5 has no folio: printed 11 is followed by printed 13, so printed 12 is the one gap. The
contents page carries the roman folio `i`, which stops the arabic series from extending onto it.
The failed page has no text and is front matter.

| PDF | Printed | What the page carries |
| --- | --- | --- |
| 1 | none | The reader raises. No ledger. The vault and the corpus show the page-failed marker |
| 2 | i | Contents: two chapters, one section, and the index |
| 3 | 10 | Heading `1 Mission Design` |
| 4 | 11 | Heading `1.1 Orbit Window`. The reader says `3.2` and the layout engine says `3.3` |
| 5 | 12, gap | A body line and no folio |
| 6 | 13 | Two columns. The left column stays before the right |
| 7 | 14 | Heading `2 Propulsion`, display formula `E = mc^2` numbered `(2-1)`. The planted kill dies once on this page's OCR |
| 8 | 15 | Ruled table `Table 2-1. Stage loads.` with the rows the table engine returns |
| 9 | 16 | Captioned figure `Figure 2-1. Transfer geometry.` and the one unread drawing |
| 10 | 17 | Index. `transfer` points at printed 11 |
| 11 | 18 | A bottom-heavy band rotated 180 degrees, so the signal reads 180. The band lands inside the reader box |

Folios sit below the contents-density band. A folio inside that band is one more contents-like
line, and a short page then continues the contents and loses its heading. The unread drawing is
thin lines with paper between them, inside the figure box and outside every text box. A solid
block is absorbed by the local-median ink mask and never becomes an unread region. The citation
`Figure 9-9` names nothing in the book.

## What the chain checks

`test_synthetic_book_reaches_a_validated_corpus` runs two copies. One is interrupted by a
`SimulatedKill` during OCR of the formula page, leaving that page's `.ocr.partial` and no `ocr`
directory. Resume commits that stage and does not repeat the pages already rendered: the page
images match the uninterrupted run. The failed page stays a terminal failure.

Structure then has eleven pages, one gap, the four headings, the contents page, and no conflicts.
The vault renders the formula with its equation tag, the table grid, the figure embed, the
page-failed marker, and an unreadable marker for the drawing. Citation numbers are links, so a
caption survives as the words on either side of the number. `validate_book` is the check that
every content file is reachable, previous and next links are reciprocal, and every link, anchor,
embed, and uncertain span resolves. The two vaults match once `metadata/render.json` drops
`run_dir`, which is the absolute path of that run.

The projection keeps the open digit and the failed page as corpus markers. The reference sidecar
agrees with the vault: a resolved citation's anchor is in the vault, an unresolved citation names
why, and the index line for `transfer` is printed 11 on PDF page 4. Every citation sidecar,
reference sidecar, and metadata sidecar parses by the export contracts alone, and every marker
offset is a marker token. Ingesting this book, page provenance on every chunk, and refusing a gold
span over the unresolved marker are tested at the consumer boundary.
[Extraction record](https://github.com/volod/book-ocr/blob/v2.0.0/docs/impl/records/0030-scanned-book-recovery-book-recovery-library-extraction.md)

The reviewer enters the disputed digit. Resume, re-render, and re-validate change one content
file, the section that holds that page, and that page's review crop. The re-projection writes one
new document whose publication follows the original one, and the original file stays in place. The
failed page's marker is still in the vault and in the corpus.

## Publication and resume audit

On 2026-11-27 on an ASUS V16 V3607VH with an Intel Core 5 210H, the normal commands ran the 11-page
control and a 64-page generated book with injected engines and a 1,000-character section cap.
The larger run decoded over four times as many pages during render and validation. Each run
held at most two full decoded render arrays at a time. This bounds live decoded page memory
by page size. The run still keeps page paths and text metadata for the whole book.

The fixture interrupts OCR and then publication of both outputs. Successful OCR-stage records
survive resume unchanged. The vault retry restores the same bytes at the same destination. The
clean and resumed vault and corpus trees also match after accounting for the run directory and
the acquisition run ID and capture time. All 64 fallback PNGs match the original render files
byte for byte, including the failed page and the RGB page. Direct PDF rasterization independently
matches the pixels on three pages. The original PDF copy also matches byte for byte.

The repeated printed folio 18 remains plain text in the vault and is marked ambiguous in the
reference sidecar. Deleting the queue entries fails vault validation. Gold validation refuses a
span over the open marker. A lexical retrieval hit on PDF page 64 leads from the staged document
offset to its block, the continuation note's anchor, and the colored rectangle inside the cited
pixel region. The reviewer edit creates one new document revision. The old document stays
readable and one incoming reference updates its target to the new revision.

## Target scan diagnostic

On the same host and date, `make book-ocr` with the `render` stage processed all 1,067 pages of
aerospace engineering handbook at the scan's native resolution. The run took about
69 seconds in 43 batches of up to 25 pages. Resume reported 1,067 cache hits and zero stage
executions. The source SHA-256 was
`89101813d4c695e9f992d540e751c4e2f4b80c6550f24d5d23e1a795383cb7c8`.

For PDF pages 1, 30, 31, and 1,067, a separate CPU run used RapidOCR 3.10.0 and ONNX Runtime
1.32.0 on the original render, with signals, routing classes, block assembly, and resolution.
Resume reused all 24 stage results. The fallback PNGs matched the full scan renders byte for byte
and matched direct PyMuPDF rasterization pixel for pixel. Validation accounted for four completed
pages and 1,063 outside the selection, with zero findings and one structure-conflict warning.
The queue held three low-confidence entries. The vault linked ten printed references and left six
unresolved.

In the recorded consumer ingestion check, the local-only projection yielded 60 fixed
180-character chunks from three documents, each with scan provenance. All 296 citation rows
led to existing vault anchors after the repair.
[Publication audit record](https://github.com/volod/book-ocr/blob/v2.0.0/docs/impl/records/0028-scanned-book-recovery-book-publication-and-resume-audit.md)
Previously, 54 rows from PDF page 30 pointed at a missing anchor in its second note. At caps of
200, 500, 1,000, and 12,000 characters, the vault and corpus selected the same 60, 26, 13, and 3
note paths respectively. At the smallest cap, the pre-fix layouts selected 66 and 64 paths.
A repeat at the default cap reproduced hashes and symlink targets for all 21 vault members
and 12 corpus files.
The diagnostic exercises these publication and provenance paths before full-book recognition.

## Provisional MinerU profile

The [MinerU Standard profile](../../../../samples/aerospace-engineering/provisional-mineru-standard.yaml)
selects 25-page batches and the original native-resolution render. MinerU 4.2.3 reads each page
once into middle JSON, retaining block coordinates for equations, tables, figures, and text.
The `layout` reading supplies `blocks` and `resolve`. Signals and primary classes describe
the pages and the review load. The profile follows the
[unscored handbook pilot](tool-selection.md#handbook-pilot-reading), whose 25 warm recognition
calls averaged 11.115 seconds per page, or 3.3 hours projected for 1,067 pages. The run keeps
the scan and projection local-only. Its reference accuracy and release profile remain open.

On 2026-11-28, on an HP ZBook Fury G1i with an RTX PRO 3000 Blackwell laptop GPU (12,227 MiB),
`make book-ocr` selected all 1,067 pages of the same SHA-256 above. The interruption occurred
after 22.3 seconds, with 78 committed stage records including three MinerU readings. Resume
picked up at PDF page 4. The committed records retained their SHA-256 digests, and the resume log
contained no new execution of any of those stages.

The first 100 pages were published from a separate cache-only run that reused all 600 stage
results. Vault validation accounted for 100 completed pages and 967 outside that selection,
with zero findings. Two renders matched across 277 files and symlinks, and the 100 fallback
PNGs matched the original render bytes. The vault resolved 295 printed references, left 184
ambiguous and 406 unresolved, and reported nine structure conflicts and seven fallback folios.
Of the 107 notes, one continuation held a figure and page furniture with no text to project.
Ingest retained all 106 projected documents. All 2,611 fixed 180-character chunks carried
source-PDF page provenance covering all 100 selected pages, and all 1,243 citation rows pointed
to existing vault anchors. The review queue held zero entries. MinerU supplied no confidence
score for any of the 1,627 block readings, so the queue measures flagged issues within this
profile's available signals.

### Full provisional run

The full run completed 43 batches and all 1,067 pages through render, signals, classes,
layout, blocks, and resolve. It reused 3,201 artifacts for the render, signals, and class stages
from the same scan. There were zero failed stages. The two invocations used 7,659 seconds
(2.13 hours) of wall time, including preflight and excluding the pause between invocations.
The elapsed time including the pause was 7,679 seconds. The 1,067 successful recognition calls
averaged 7.162 seconds. The earlier warm-pilot projection was 11,860 seconds (3.29 hours) on an
RTX 5050 laptop.

The vault has 1,218 content notes. Validation accounted for every page with zero findings.
It reported 42 structure conflicts and 650 fallback folio mappings. Of the printed references,
5,800 resolved, 2,548 remained ambiguous, and 3,397 remained unresolved. Of the unresolved,
445 were printed-page references in a mapping gap. The report preserves these limitations for
operator review.

The resumed run and a fresh render from the same cache matched across 3,174 files and
symlinks. All 1,067 fallback PNGs matched the cached render bytes, and the vault's PDF matched
the source SHA-256. Ingest retained all 1,216 local-only projected documents. All 32,062
fixed 180-character chunks carried source-PDF provenance, together covering every input page.
All 13,791 citation rows resolved to existing vault anchors. Two vault continuation notes had
no projected text. Other notes supplied citations for both pages.

The review queue was empty across every primary class and all 72 inferred chapter or
outside-chapter groups. The primary-class counts were 38 dense formulas, 56 grey background,
34 gutter or corner text, 120 labelled diagrams, 31 landscape, 58 large tables, 425 multi-column,
223 normal, 26 severe curvature, and 56 small footnotes. MinerU supplied no confidence score
for any of the 18,044 block readings. The queue is a count of issues detected by the available
signals. Accuracy and the inferred chapter and printed-page mappings await
[release review](../../plan.md#human-assisted-tasks).

### Full run on an 8 GB laptop GPU

On 2026-11-29 the same profile ran over all 1,067 pages under the current library on the ASUS V16
V3607VH with a GeForce RTX 5050 Laptop GPU (8,151 MiB). All 6,402 page stages completed in
3.67 hours. MinerU held up to 3,044 MiB and read every page on the GPU, averaging 11.70 s per
call. The run produced the same 18,044 readings, 1,218 content notes, 42 structure conflicts, and
650 fallback folios as the run above, with every reference count within 0.9%. It published 700
figure assets, 534 of them captioned. The `local-only` corpus of 1,216 documents cites all 1,067
pages. A cache-only resume under the
[GPU guards](pipeline-and-resume.md#gpu-requirement) reused all 6,402 stages. A repeat render and
projection reproduced 3,171 vault files and 4,864 corpus files byte for byte. The
[audit record](../../records/0036-scanned-book-recovery-scanned-book-recovery-implementation-audit.md#full-mineru-gpu-run-on-the-target-scan)
has the table.

### Release candidate, 2026-12-01

The same profile with `upright: true`, after the Stage 1 audit's fixes, ran over all 1,067 pages
on the same ASUS host and GPU in 4 h 42 min (6,402 of 6,402 stages, none failed; MinerU held GPU
memory in 91% of five-second samples, at most 3,046 MiB). Against the run above: 919 pages carry an
observed printed number instead of 417, and three `folio-break` conflicts name the scan's repeated
chapter 17, its missing printed pages 527-564, and its appended chapter 5. The contents yield 194
entries instead of none, the hierarchy holds one index section instead of 30, structure conflicts
are 159 meaningful ones, and printed references resolve 8,450 times instead of 5,785 (1,774
unresolved instead of 3,374). The vault (1,191 content notes, 698 figure assets, 1,382 concept
notes) validates with 0 findings; the `local-only` corpus holds 1,189 documents. A second
publication reproduced all 4,454 vault files and 4,756 corpus files byte for byte, and a
cache-only resume cached all 6,402 stages with every stage record unchanged. The queue is empty:
MinerU reports no confidence. The
[audit record](../../records/0049-pdf-source-ontology-stage-1-implementation-audit.md#release-candidate-run-on-the-target-scan)
has the table.

### CUDA run of the branch code, 2026-12-02

The [CUDA variant](../../../../samples/aerospace-engineering/mineru-standard-cuda.yaml) of the
same profile, from the branch after the release candidate, ran over all 1,067 pages on the RTX
PRO 3000 Blackwell laptop (12 GB, driver 620.70.06, CUDA 13.2 toolkit) in 3 h 00 min: 6,402 of
6,402 stages, none failed. Only `layout` used the GPU: MinerU 4.2.3 through one vLLM 0.30.0
server per 25-page batch. Each of the 43 servers was healthy 27.1 s after it started. A page then
took 8.4 s at the median and 9.9 s at the 90th percentile. In five-second samples the server held
GPU memory 89% of the time, at most 6,216 MiB, and peak RSS was 4.1 GB. The
[engine comparison](tool-selection.md#mineru-standard-on-a-cuda-host) shows its readings equal
the Vulkan ones word for word on the six frozen-pilot pages.

The structure had 924 numbered pages, 649 hierarchy nodes, and 176 conflicts (641 and 115 after the
fifth re-render below), three of them the `folio-break` conflicts above. Validation now names each
folio break in the processing report and no longer only counts it. The queue is empty. The vault has
1,175 content notes, 698 figure assets, and 1,435 concept notes, and validates with 0 findings and 7
warnings. Printed references resolve 8,541 times, with 2,581 ambiguous and 1,769 unresolved.

The owner's first app check, A01, found the page link labelled `PDF 69-69, printed 52`. The link
opened PDF page 69 correctly, but the label put the PDF page first, and the scan shows 52. The
vault was re-rendered from the same run on 2026-12-03 with
[page labels](structure-and-rendering.md) that give the book's page first (`p. 52 (PDF 69)`);
its counts and validation are unchanged. That re-render also showed that `metadata/render.json`
hashes the same before and after, because it records the run, the options, and the file names,
not their contents. The checklist is therefore bound to a content digest of the vault, whose
method the checklist file states. A second re-render the same day gave every note, scan, crop,
and asset a [book-ordered name](structure-and-rendering.md#what-a-reader-opens) and added the
`05_Pages.md` page index; counts and validation are again unchanged, and the checklist is bound
to its 4,491 files. The page index shows that PDF 545-577 are pixel-identical copies of PDF
511-543 and that printed 527-565 are absent from the scan: a defect of the source PDF, which the
folio-break warnings already report. A third re-render added the
[scan-defect marks](scan-defects.md): 56 duplicate pages in two runs, one gap with chapter 18
inside it, four chapters whose heading was not recognized, 26 headings out of section order on
13 pages, and 18 turned pages, each a callout in its notes and a line or row in `05_Pages.md`.
The gap stays missing pages, not skipped numbers, because the contents lists chapter 18 in it.
Validation is unchanged, and the checklist was bound to `c1c58c47...`.

A fourth re-render on 2026-12-04, from the same run with no recognition rerun, applied the
[note boundaries](structure-and-rendering.md#note-boundaries): a section keeps its text above the
next heading on that heading's page, a length split moves an open passage on with the passage that
finishes it, and a sentence still cut by a note boundary carries a link each way. The vault went
from 1,175 to 843 content notes: the 332 that went away were notes of a parent node holding only
the end of a section. Flow joins rose from 674 to 822, moved assets from 244 to 281, and
join-unclear flags from 112 to 138, because passages that had been in different notes now meet in
one flow. Printed references resolve exactly as before, and validation is unchanged at 0 findings
and 7 warnings. The content digest is `53101e76...` over 4,159 files, and a second render to
another directory gave the same digest. The corpus projection of the run changed with the notes:
1,173 documents became 843, holding the same 13,449 ledger blocks once each, and all 13,571
vault-file and anchor citations of the new projection resolve in the new vault. The knowledge
package built from it is therefore not the one KN Event Horizon checked at the release candidate.

**Content audit (agent).** A seeded sample (seed 0) of 4 body passages, 4 formulas, 3 captions, 3
headings, and a table with 17 rows and its caption was read against its scan crops. 14 of 15
blocks agree. All 85 table cells, the table's caption, every formula, and every equation number
agree. The one fault is `Chaps,` for `Chaps.` on PDF 729. Two of the table's five column-header
symbols are too faint on the scan to judge. **Paragraph continuity:** 447 page breaks end a body
block in lowercase or with a comma. The heuristic also counts lists. Of those breaks:

- 147 continue in the same paragraph;
- 190 continue in the next note, because a note ends at that page;
- 47 are interrupted in the same note by a caption, table, footnote, formula, or heading placed at
  the page edge;
- 23 have only page furniture between them, mostly lists;
- 32 were not found verbatim, because a reference link rewrote the text.

A reproduction of that count found 195 breaks continuing in another note: 176 in a later note
of an ancestor node, the section's tail above its sibling's heading; 11 after a heading the
layout placed above the continuation; and 8 at character-cap splits of one section. After the fourth
re-render the audit was rerun, this
time from `metadata/flow.json` rather than the ledger, so a caption or a furniture block is no
longer read as the next page's text. It compares the last passage or list fragment of each page
with the first one of the next page: 444 breaks end in lowercase or a comma. On the vault before
the change, 159 of them joined in one paragraph, 91 stayed apart in one note, and 194
continued in another note. On the current vault:

| Mid-sentence page break | Before | After |
| --- | --- | --- |
| Joined in one paragraph | 159 | 274 |
| Apart in the same note | 91 | 157 |
| In another note, with both links | 0 | 9 |
| In another note, without a link | 194 | 4 |

None of the four is a cut sentence. One is a preface signature before chapter 1's heading read
as body (PDF 17); one is a run of bullets the layout read as one passage (PDF 326); one is a list
entry without a full stop before a new paragraph (PDF 375); and one is the end of appendix I
before the scan's repeated pages (PDF 1045). The vault holds 11 link pairs, two of them across
breaks the audit does not count; each was read, and each joins the two halves of one sentence.
A link between unrelated passages, or a cut sentence a reader finds without a link, would
overturn this.

On that vault, PDF 957 and 958 opened a `chapter-29` note inside section 30.4, because chapter 30
had no node. The fifth re-render below files them under chapter 30.

A fifth re-render on 2026-12-04, from the same run with no recognition rerun, rebuilt the
structure with [contents-anchored chapter headings](structure-and-rendering.md#how-a-node-is-earned):
chapters 16, 20, 22, 28, and 30 and appendices A, B, E, and F open their own notes at their printed
page; chapter-opening outlines and another chapter's table rows are no longer headings; and every
node id is unique, so the contents entry for chapter 17 opens chapter 17 rather than the
References note on PDF 370. Content notes went from 843 to 833, flow joins from 822 to 818, and
printed references now resolve 8,777 times (8,541 before), with 2,514 ambiguous (2,581) and 1,600
unresolved (1,769), because citations such as `Sec. 1.5` and `Chap. 20` now have one target.
Validation is unchanged at 0 findings and 7 warnings, and the vault reports no unrecognized
chapter heading and no heading out of section order. The content digest is `d560b232...` over
4,149 files; a second render to another directory gave the same digest, and the same script gave
`53101e76...` for a render of the previous structure. The corpus projection holds 833 documents
with the same 13,449 ledger blocks once each, no logical key twice, and all 13,585 citations
resolving in the new vault. Figures of the anchored chapters moved from `assets/references/` to
their chapter's folder.

**App checklist.** On 2026-12-04 all 21 items of the app checklist passed against the vault bound
to `c1c58c47...`, were rebound to `53101e76...` after the fourth re-render, and to `d560b232...`
after the fifth: there, 12 anchored items read as before in their new notes, A01 and A07 differ
only in a citation that now resolves, A02 and A10 only in their figure's asset folder, and the
vault-wide items were recounted. The fourth re-render
renamed notes and merged the parent notes into their sections. Each anchored item's page reads as
before in its new note, link targets aside, except A12 and A13, whose notes were merged; their
references were re-checked and resolve. The vault-wide items were recounted. The owner judged the
checklist a mechanical check and had the agent work it
against the vault files: link targets and anchors, the folio on each linked PDF page, formula
structure for MathJax 3, table structure, embeds, and next/previous reciprocity over the whole
vault. The `#page=` link form rests on the owner's own check in Obsidian 1.15.1. A MathJax
render, an Obsidian release that handles `#page=` differently, or a re-render that changes a
checked note would reopen the affected items. The paragraph splits at note boundaries
([record 0059](https://github.com/volod/book-ocr/blob/v2.0.0/docs/impl/records/0059-scanned-book-recovery-book-note-boundary-continuity.md))
and
the unrecognized chapter headings
([record 0060](https://github.com/volod/book-ocr/blob/v2.0.0/docs/impl/records/0060-scanned-book-recovery-book-chapter-heading-recovery.md))
that
the checklist round found are fixed.

## Full hybrid CPU run

On 2026-11-29, on the ASUS V16 V3607VH with the Intel Core 5 210H, the
[hybrid profile](pipeline-and-resume.md#hybrid-pdf-recovery) at stage version 4 ran over all
1,067 pages of the same scan. Native 150 dpi RGB renders went through PyMuPDF 1.28.2, OpenCV
5.1.0, and Tesseract 5.5.0 with English data. The profile reads on the CPU only, so the host's
RTX 5050 Laptop GPU stayed idle. A `SIGKILL` 414 seconds in, during PDF page 203's `hybrid` stage, left
827 committed stage records. Resume discarded the partial attempt and reused all 827 with their
digests unchanged. It ran the remaining 3,441 in 1,704 seconds. The two invocations totalled
35.3 minutes of wall time at 552 MB peak RSS. `hybrid` took 1.75 seconds per page. All 4,268
page stages completed with no OCR errors, and every page took the OCR route.

The baseline vault had 1,621 content notes, 3,805 figure assets, and 66,873 review crops. Validation
reported zero findings and four warnings: 699 structure conflicts, 862 fallback folio mappings,
1,844 ambiguous printed references, and 107 references in a mapping gap. The 2,945 resolved
references became links. The `local-only` corpus has 1,611 documents. Their citations cover all
1,067 pages and 8,057,994 characters. The 559 queue entries absent from the corpus all sit on
running headers or folios. A cache-only resume reused all 4,268 stages. A second render and
projection reproduced all 73,375 vault files and 6,444 corpus files byte for byte.

In the baseline, 58.6% of OCR lines fell below the confidence bar, giving 66,834 low-confidence
queue entries. The stage proposed 9,770 visuals on 1,057 pages, including missed print on the
index pages. The
[audit record](../../records/0036-scanned-book-recovery-scanned-book-recovery-implementation-audit.md#full-hybrid-run-on-the-target-scan)
has the baseline measurements.

The version 5 rerun on 2026-11-29 reused all 1,067 renders on the same CPU host and used the
same engine and language data. Figure proposals fell to 2,295 on 845 pages, a 76.5% drop.
Published figure assets fell from 3,805 to 1,612. The labelled graph on PDF page 350 kept a
byte-identical crop. The 113,964 proposals carrying OCR text matched the baseline exactly.
The review queue has 9,637 unreadable entries with crops. All 7,475 removed figure proposals
have an exact-coordinate match to a marker and crop in the vault and queue. Vault validation
reported zero findings. Curved table rules and joined print can still produce false positives,
as on PDF page 633. The
[visual precision record](https://github.com/volod/book-ocr/blob/v2.0.0/docs/impl/records/0038-scanned-book-recovery-book-hybrid-scan-visual-precision.md)
holds the page-level checks. The release profile still waits on the pilot reference.

The second audit pass on 2026-11-29 took the version 5 run through publication on the same CPU,
with the GPU idle. The `local-only` corpus has 1,659 documents citing all 1,067 pages and
8,340,290 characters. It carries 73,387 marker tokens, 9,673 of them for unread regions. Of the
73,946 queue entries, the 559 without a corpus marker all sit on running headers or folios. A
cache-only resume reused all 4,268 stages with unchanged records, although the run's
`reuse_from` directory was gone. A power loss during a re-render left a staging tree beside the
vault and no published file changed. The next render reproduced all 152,246 vault, metadata, and
review files byte for byte, and the re-projection reproduced all 6,636 corpus files. A fresh run of
56 pages, including the graph, curved-table, and index pages, was killed and resumed. It matched
the whole-book readings, ledgers, and resolved text byte for byte. The
[audit record](../../records/0036-scanned-book-recovery-scanned-book-recovery-implementation-audit.md#second-pre-release-pass-hybrid-stage-version-5)
has the table.

## How to run

The generated books run in `make ci` using CPU fixtures. The
[book-ocr guide](../../../guide/usage.md) gives the commands for a local scan.

## What would overturn it

A resumed vault whose notes differ from the uninterrupted run once `run_dir` is set aside. A
reviewer edit that changes a second content file. A gold span over the open marker that
validates. The failed page rendering as prose. A second gap, or a heading that the contents
continuation swallows because a folio was counted as a contents line. Any growth in live decoded
pages beyond the bound, a retry that loses the prior vault, a linked repeated folio, or a
citation row whose note, anchor, and source pixels disagree would reopen the publication audit.
Any repeat of a committed stage on resume, differing vault bytes from the same cache, or a
chapter or class count that disagrees with the queue would reopen full-run qualification.
