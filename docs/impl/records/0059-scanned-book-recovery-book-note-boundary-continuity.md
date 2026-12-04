# 0059 -- book-note-boundary-continuity

## Work contract

```markdown
#### book-note-boundary-continuity

A note ends at a heading or a page-range split, and a sentence that crosses a page break can end
up cut there: it stops at the bottom of one note and finishes at the top of the next, with
nothing to say so. On the target book's CUDA run, 190 of 447 mid-sentence page breaks continue
in the next note
([record 0058](records/0058-scanned-book-recovery-book-vault-obsidian-acceptance.md)). A reader
of one note meets a half sentence and a fragment, the confusion the owner asked the vault to
remove before the final release.

- Serves: `scanned-book-recovery` -- [Scanned book recovery](../design/spec.md#scanned-book-recovery)
- Agent status: RUN NEEDED
- Dependencies: the target book's CUDA run of record 0058 under `$DATA_DIR` for the recount; no
  recognition rerun.
- User-visible outcome: a paragraph that crosses into the next note either reads whole in the
  note where it starts, or ends with a link to where it continues and resumes with a link back.
- Scope boundary: in scope -- the renderer's note boundaries: keep a paragraph whole in the note
  it starts in when no heading lies between its two parts, and mark the cut with continue and
  continued-from links where one does. Out of scope -- moving headings, changing page anchors or
  `#page=` targets, and the corpus projection, which must stay byte-identical.
- Data and artifact paths: `src/book_ocr/render/` (segmentation and note writing), a synthetic
  fixture in `tests/recovery/`, the re-rendered vault and its recount under `$DATA_DIR`.
- Execution path: a fixture with a sentence across a page break at a note boundary, with and
  without a heading between its parts; re-render the target vault in place; rerun the
  paragraph-continuity audit; rebind the app checklist.
- Acceptance gates: the fixture reads whole or carries both links; on the target vault no
  mid-sentence page break continues in another note without a link; the projection, anchors,
  and validation are unchanged; the checklist items whose notes changed are re-verified; `make
  ci` passes.
- Documentation target: [Structure and rendering](current/book-recovery/structure-and-rendering.md).
```

## Implementation and decisions

- **Cause.** A reproduction of record 0058's audit found 195 mid-sentence page breaks continuing
  in another note (the record counted 190 with a slightly different heuristic). 176 of them came
  from one rule: the structure ends a node's page range on the page before the heading that
  closes it, and the renderer gave a block only to a node whose range covered its page. The top
  of that page, above the closing heading, fell to the parent node, so the vault opened a parent
  note that held only the end of the section (`ch01_introduction_p4_pdf21`, between 1.1 and 1.2).
  11 more continued below a heading the layout placed above the continuation, and 8 were
  character-cap splits of one section.
- **Scope change (owner decision, 2026-12-04).** The task kept the corpus projection
  byte-identical. Keeping those paragraphs whole needs the ownership fix in the span code that
  the projection shares, and the projection names each block's vault note and anchor, so the
  vault cannot change alone without leaving the projection's citations dangling. Asked to choose,
  the owner chose the fix in both. The projection's documents change; its contracts and schemas
  do not. KN's consumer check reruns on the final build, which `book-chapter-heading-recovery`
  would have required anyway.
- **Ownership** (`src/book_ocr/render/ownership.py`, split out of `segment.py`). A node also owns
  the blocks on its closing heading's page that come before that heading. The closing heading is
  the next node in document order outside the node's subtree, found by position: the scan's
  repeated pages repeat node ids, and a lookup by id took the closer from the repeated chapter 5.
- **Length splits** (`src/book_ocr/render/segment.py`, `continuity.held_passages`). A part never
  ends on an open passage that the next unit finishes: the open passage, and any open passages
  before it that it finishes in turn, move into the next part. The units between them stay. A
  first version moved those units too and broke one ontology link (`^fig-14-23`): the vault marks
  some figures as ornaments and the projection does not, so the units between differ between the
  two layouts, and the projection named the other part. Moving only the passages makes both cut in
  the same place.
- **Links** (`src/book_ocr/render/continuity.py`, rendered by `documents.layout_files`). An open
  passage whose continuation still opens a later note ends with `*Continues in* [...]`, and the
  continuation opens with `*Continued from* [...]`, each to the other's page anchor. Note bodies
  are now rendered after all notes are laid out, so both names are known. The projection ignores
  the links. The tail-opening test moved from `flow/joins.py` to `flow.lines.continues_text`, so
  the flow join and the note boundary use one rule.
- **Continuation rules, from the target vault.** A list entry can be the open half ("hostile use
  of" / "environmental modification"). A tail can open with a printed citation the reference
  grammar reads ("Based on" / "Table 21-18 with"). With no heading between, a capitalized name
  can run across ("Equivalent Isotropically" / "Radiated Power"). The name rule first added 17
  links across a heading; those read joined a chapter outline or a byline to the next section's
  first sentence, so the rule does not cross a heading. A caption whose "Table" was read as a bullet
  (`- 19-8. Slewing ...`) took
  a link from the paragraph above it; such an entry is now passed like a caption. An index never
  links.
- **Found, not fixed here.** The References node on PDF 370 has the id `book/chapter-17`, so the
  contents entry for chapter 17 opens it (unchanged by this task). Routed to
  `book-chapter-heading-recovery`.

## Acceptance evidence

Status: **accepted** on 2026-12-04.

What ran: `book-ocr render` and `project` over the 2026-12-02 CUDA run of the target scan (record
0058), with no recognition rerun, on the RTX PRO 3000 Blackwell laptop. Rendering uses no GPU.

| Gate | Result |
| --- | --- |
| Fixture | `tests/recovery/test_note_continuity.py`: a section whose sentence turns the page above the next heading reads whole and validates; one that resumes below a heading carries both links to existing anchors; a length split moves only the open passages; a list entry, a citation opening, and a name continue; a capital opening, an intervening list, an index, a chapter outline before a heading, and a misread caption do not. The three behaviour tests failed on the code before the change |
| Target vault | 1,175 -> 843 content notes; flow joins 674 -> 822. Audit of 444 page breaks whose last passage or list fragment ends in lowercase or a comma: 274 join in one paragraph (159 before), 157 stay apart in one note (91), 9 cross a note with both links (0), 4 cross without a link (194). None of the four is a cut sentence: a preface signature (PDF 17), bullets read as one passage (PDF 326), a list entry without a full stop (PDF 375), the end of appendix I before the scan's repeated pages (PDF 1045). All 11 link pairs in the vault were read, and each joins one sentence |
| Anchors and projection | Anchor form, `#page=` targets, and printed references unchanged: resolved 8,541, ambiguous 2,581, unresolved 1,769. Projection 1,173 -> 843 documents with the same 13,449 ledger blocks once each; all 13,571 vault-file and anchor citations resolve in the new vault. Changed by the owner's decision above |
| Validation | 0 findings, 7 warnings, as before. A second render to another directory gave the same content digest `53101e766c81ced81a306ac55daa8c633902549700a26c774b6dc3fad3a70dfc` (4,159 files) |
| App checklist | `samples/aerospace-engineering/obsidian-app-checklist.json` rebound from `c1c58c47...` to `53101e76...`. 14 anchored items read as before in their new notes, link targets aside; A12 and A13, whose parent notes were merged, re-checked, and each reference resolves; A15-A19 recounted (842 reciprocal next/previous pairs, 847 contents links none broken, 1,435 concept links, 2,288 notes with 2,287 linking, 3 folio-break warnings). The local companion carries the new note names |
| `make ci` | Passed, 743 tests |

The [full-run evidence](../current/book-recovery/full-run-evidence.md#cuda-run-of-the-branch-code-2026-12-02)
and [note boundaries](../current/book-recovery/structure-and-rendering.md#note-boundaries) carry
the durable result. The audit and link listings, the render log, the projection, and a snapshot
of the vault's notes before the change sit beside the run evidence under `$DATA_DIR`.

## Handoff

- Closed. The plan went from 7 tasks (3 agent, 4 human) to 6 (2 agent, 4 human).
  `book-ocr-release` no longer requires this task, and its step notes that KN's consumer check
  reruns on the final build. `stage-1-finalization` step 2 names only
  `book-chapter-heading-recovery`. `book-ontology-vault-review` re-renders the four profile
  vaults and the corpus vault, which predate this change, and redraws their checklist before the
  operator's step. `book-chapter-heading-recovery` also owns the duplicate `book/chapter-17` id.
- Capability affected: `scanned-book-recovery` (vault note boundaries; projection document
  boundaries). Registry status unchanged.
