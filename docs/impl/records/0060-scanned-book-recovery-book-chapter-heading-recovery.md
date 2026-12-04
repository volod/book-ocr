# 0060 -- book-chapter-heading-recovery

## Work contract

```markdown
#### book-chapter-heading-recovery

The contents lists chapters whose headings recognition missed. On the target run chapters 16,
20, 22, and 28 have no chapter node, so their notes are named `references` after the part
before them, and chapter 30's sections are filed under chapter 29 (PDF 950-958), whose contents
entry did not match either. Chapter-opening outlines and numbered table rows become headings:
26 headings out of section order on 13 pages. The vault marks each case
([scan and book defects](current/book-recovery/scan-defects.md)); the hierarchy is still wrong.
The References heading on PDF 370 also takes the node id `book/chapter-17`, so the contents
entry for chapter 17 opens that References note ([record 0059](records/0059-scanned-book-recovery-book-note-boundary-continuity.md)).

- Serves: `scanned-book-recovery` -- [Scanned book recovery](../design/spec.md#scanned-book-recovery)
- Agent status: RUN NEEDED
- Dependencies: the target book's CUDA run of record 0058 under `$DATA_DIR`; the structure stage is
  rebuilt from its ledger, with no recognition rerun.
- User-visible outcome: every chapter the contents lists that the scan holds opens its own note
  at its printed page, its sections nest under it, and an outline or a table row is not a
  heading.
- Scope boundary: in scope -- anchoring an unmatched contents chapter at the page carrying its
  printed number and a heading-like block there, matching contents entries whose OCR differs
  from the heading, and keeping chapter-opening outlines and numbered table rows out of the
  hierarchy, and a node id no other node holds. Out of scope -- page identity (anchors stay PDF
  pages), the review queue, and the package record that `book-package-scan-defects` owns.
- Data and artifact paths: `src/book_ocr/structure/`, synthetic fixtures in `tests/recovery/`,
  the rebuilt structure and re-rendered vault under `$DATA_DIR`.
- Execution path: fixtures with an unrecognized chapter heading, an opening outline, and a
  numbered table; rebuild the target run's structure; re-render in place; compare the defect
  counts; rebind the app checklist.
- Acceptance gates: the fixtures give the expected hierarchy; on the target run no chapter whose
  page is in the scan is reported unrecognized, chapter 30 holds 30.1-30.6, and each heading
  still out of section order is explained in the record; validation is clean; the checklist
  items whose notes moved are re-verified; `make ci` passes.
- Documentation target: [Structure and rendering](current/book-recovery/structure-and-rendering.md)
  and [scan and book defects](current/book-recovery/scan-defects.md).
```

## Implementation and decisions

- **Causes, from the target run.** A chapter opening is read as one block: the number and title,
  the byline, and the chapter's outline (`16 Communications Payloads` / authors / `16.1 ...`).
  Joined, the block is far over the eight words a heading line may have, so chapters 16, 20, 22,
  and 28 and appendices A, B, E, and F had no node. OCR lost the contents lines of chapters 26
  and 30, so chapter 30 had no entry either, and its sections fell under chapter 29. The
  contents parser joined `Appendices` with appendix A's line and left every appendix entry
  without its letter, so no appendix entry could match by number. The outline lines of 11
  chapter openings were separate blocks spread down the page, too far apart for the existing
  section-list rule, and became headings. Unnumbered nodes took the id `chapter-NN` from their
  sibling ordinal, which equals a chapter number from 10 on, and a chapter the scan repeats took
  its first copy's id: 49 ids were each held by two to four nodes, among them `book/chapter-17`
  by the References note on PDF 370 and both copies of chapter 17.
- **Contents anchors** (`src/book_ocr/structure/anchors.py`). A contents chapter or section entry
  that no heading matched is looked for on the page carrying its printed number, then a page
  either side. The first printed line of a non-furniture block that opens with the entry's
  number is its heading: in the top 30% of the page for a chapter, anywhere for a section, and
  the last such line on the page, because an opening's outline lists its sections above the
  first one's heading. The node takes the contents title and `numbered-heading` evidence;
  reconciliation then adds `contents`. A chapter whose contents line is missing but whose sections
  are listed is looked for on its first section's printed page or up to two pages before it, and
  takes the title the page prints. An anchor needs both the number on the page and the page the
  contents gives, so a body line that merely starts with a number is never one.
- **Previews** (`src/book_ocr/structure/previews.py`). On a numbered chapter's opening page, a line
  numbered under that chapter is an outline line when the contents puts that section more than a
  page later, or the same number heads a later line before the next chapter. A section numbered
  under an earlier chapter than the one it falls in, whose title is not that number's contents
  title, is a table row, and so are its subsections. A repeated section with the contents title
  stays, so a scan's repeated run keeps its headings. The build anchors, drops previews, then
  anchors again, so a section whose only heading was an outline line is found on its own page
  (16.4 on PDF 508 rather than the outline on PDF 472).
- **Appendix entries** (`src/book_ocr/structure/contents.py`). After an `Appendices` title, a
  contents line `A Title .... 947` is appendix A. The title row itself is not an entry.
- **Titles** (`src/book_ocr/structure/reconcile.py`). A matched heading whose title is the contents
  title followed by more words takes the contents title: appendix I read `Earth Satellite
  Parameters Nicola Sarzi-` and is now `Earth Satellite Parameters`.
- **Ids** (`src/book_ocr/structure/tree.py`). A numbered node keeps the id its number gives; an
  unnumbered one is named by its title (`book/chapter-references`); any id already taken among
  siblings takes the next free `-2`, `-3` in reading order (`book/chapter-17-2`,
  `book/chapter-references-12`). Ids of unnumbered nodes change form (`chapter-04` became
  `chapter-references`). The structure contract and schema do not change; the projection's
  logical keys for those nodes do, which the final build's KN consumer check covers.

## Acceptance evidence

Status: **accepted** on 2026-12-04.

What ran: `book-ocr structure`, `render` (with the page-image fallback, symlinked source, into
the existing vault), and `project` over the 2026-12-02 CUDA run of the target scan (record 0058),
with no recognition rerun, on the RTX PRO 3000 Blackwell laptop. Structure and rendering use no
GPU.

| Gate | Result |
| --- | --- |
| Fixtures | `tests/recovery/test_structure_chapters.py`: a chapter opening read as one block with its byline is anchored at its printed page with its sections under it; its outline blocks and another chapter's numbered table rows are not headings; a chapter whose contents line is missing is found from its section; a section whose heading line runs into prose is anchored; a repeated section with its contents title stays; appendix entries are lettered and anchored; every node id is unique and a numbered chapter keeps its own. All five failed on the code before the change |
| Target hierarchy | 649 -> 641 nodes, 176 -> 115 conflicts. Chapters 16, 20, 22, 28, 30 and appendices A, B, E, F each open their own note at their printed page; chapter 30 holds 30.1-30.6 (PDF 950-958). 12 section entries anchored (4.2, 5.4, 5.5, 7.3, 8.4, 10.3, 14.7, 15.2, 20.4, 23.5, 29.2, 29.4). 29 nodes dropped: 18 outline lines on 11 opening pages, 9 table rows (`7.1`-`7.3.4` on PDF 326-327), `3.2.2` and `3.3` of an example document on PDF 140; every previewed section keeps its real node. Contents entries with no heading 31 -> 12: chapter 18 and its 8 sections (in the scan's gap), Part I and Part III (no part nodes), appendix G (`Web only`). No id is shared |
| Defect counts | Unrecognized chapters 4 -> 0; headings out of section order 26 on 13 pages -> 0, so none remains to explain. Duplicates, the gap with chapter 18, and the 18 turned pages unchanged |
| Vault | 843 -> 833 content notes; flow joins 822 -> 818. Printed references resolved 8,541 -> 8,777, ambiguous 2,581 -> 2,514, unresolved 1,769 -> 1,600. Ontology unchanged (1,435 concepts, 77 aliases, 211 relationships). The contents entry for chapter 17 opens chapter 17, and its repeated copy its own note |
| Validation | 0 findings, 7 warnings, as before. Content digest `d560b2322390ccc7b3ca1c3d5bf73768fee3eb9d5ae3bf8dad64500d66d97153` (4,149 files), the same from a second render to another directory; the same script gives the recorded `53101e76...` for a render of the previous structure |
| Projection | 843 -> 833 documents holding the same 13,449 ledger blocks once each, no logical key twice; all 13,585 vault-file and anchor citations resolve in the new vault |
| App checklist | `samples/aerospace-engineering/obsidian-app-checklist.json` rebound from `53101e76...` to `d560b232...`. 12 anchored items read as before in their new notes, link targets aside. A01 and A07 differ only in a citation that now resolves (`Sec. 1.5`, `Chap. 20`); A02 and A10 only in their figure's asset folder, now the chapter's; each re-checked. A05, A08, A12, A14 take their new note anchors; A12-A14's references resolve. A15-A19 recounted with a script that reproduces the previous counts on the previous vault: 832 reciprocal next/previous pairs, 840 contents links none broken, 1,435 concept links, 2,278 notes with 2,277 linking, 3 folio-break warnings. The local companion carries the new note names |
| `make ci` | Passed, 748 tests |

The [structure evidence](../current/book-recovery/structure-and-rendering.md#evidence),
[full-run evidence](../current/book-recovery/full-run-evidence.md#cuda-run-of-the-branch-code-2026-12-02),
and [scan and book defects](../current/book-recovery/scan-defects.md) carry the durable result. The
structure and render logs, the projection, and a snapshot of the notes and structure before the
change sit beside the run evidence under `$DATA_DIR`.

**Limits.** An anchor needs the entry's number at the start of a block's first printed line on
the contents page or a neighbour; a chapter whose number recognition dropped stays a
`contents-without-heading` conflict and a defect callout. An outline line whose section the
contents does not list and no later heading repeats stays a node. Part titles are not nodes on
this scan: Part II's contents line lies in the header band, and no part heading was read.

## Handoff

- Closed. The plan went from 6 tasks (2 agent, 4 human) to 5 (1 agent, 4 human).
  `book-ocr-release` no longer requires this task. `stage-1-finalization` lost its step 2; its
  steps are renumbered 1-6. `book-ontology-vault-review` re-renders the profile and corpus
  vaults after this change as well as record 0059's. KN's consumer check on the final build now
  also covers the changed node ids of unnumbered nodes.
- Capability affected: `scanned-book-recovery` (structure hierarchy, node ids, vault notes, and
  projection documents). Registry status unchanged.
