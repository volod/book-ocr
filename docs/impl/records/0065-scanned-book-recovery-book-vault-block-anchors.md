# 0065 -- book-vault-block-anchors

## Work contract

```markdown
#### book-vault-block-anchors

Obsidian does not keep two kinds of the vault's block anchors where the renderer writes them
([record 0064](records/0064-scanned-book-recovery-book-obsidian-app-harness.md)). The app files a
block id written on a line of its own under the block before it, and keeps one id per block. The
renderer writes a page anchor before the page's text. On the target scan's core vault, 1,830 of
1,847 page anchors belong to the previous page's last block. A page link, an index locator, or a
concept's evidence link therefore highlights the end of the previous page, and checklist items
A17 and V01 fail in the app. Where a figure, table, or subsection anchor is followed directly by
another anchor line, the app keeps only the last. 392 of 3,897 ids are missing from its block
index, and 729 links (313 table, 252 figure, 108 subsection, 38 page, 18 section) open their note
without reaching the cited item. File checks pass both, because the ids are in the text.

- Serves: `scanned-book-recovery` -- [Scanned book recovery](../design/spec.md#scanned-book-recovery)
- Agent status: CLEAR
- Dependencies: the [Obsidian app check](current/book-recovery/structure-and-rendering.md#obsidian-app-check)
  (`make book-obsidian-harness`) and its planted shadowed-anchor case.
- User-visible outcome: in Obsidian, a link to a page anchor lands on that page's first block,
  and every id the renderer writes is in the app's block index, so each printed cross-reference
  reaches its item.
- Scope boundary: in scope -- where the renderer writes page, figure, table, equation, section,
  and subsection ids, and a vault validation check for the two placements Obsidian cannot index.
  Out of scope -- anchor names, which the projection and package cite and which stay stable, and
  Obsidian's own rule.
- Data and artifact paths: `src/book_ocr/render/`, `src/book_ocr/validate/`; tests under
  `tests/recovery/`; the re-rendered profile vaults under `$DATA_DIR`.
- Execution path: plant pages that open with a paragraph, a heading, a table, and a figure, and
  a figure or table that ends a page; write each id where Obsidian files it on its intended
  block; add the validation check; re-render the target scan's profile vaults; run
  `make book-obsidian-harness`.
- Acceptance gates: under Obsidian's rule, every planted id attaches to its intended block, and
  validation flags a planted misplacement; each new test fails on the current tree. On the
  re-rendered target vaults, the harness's anchor audit reports no id missing from the block
  index and no page anchor on the previous page's block, A17 and V01 pass in the app, and the
  projection's anchor citations still resolve. The change is listed in the release notes.
- Documentation target: [Structure and the reading vault](current/book-recovery/structure-and-rendering.md#reading-vault).
```

## Implementation and decisions

- **Obsidian's rule, measured.** Before changing the renderer, the agent opened a vault of 30
  synthetic placements in the pinned Obsidian 1.15.1 and read the block index the app built.
  - A `^name` line after a blank line names the section directly above it. That holds for a
    paragraph, a heading, a quote, a callout, display math, an HTML block, a Markdown table, a
    list, and an embed.
  - Two id lines in a row leave only the second.
  - A `^name` at the end of a paragraph, heading, or quote line works. On an HTML line it is
    lost. On a closing `$$` line it breaks the math block.
  - No placement names the block below. So a page anchor can open its page only if a section
    of its own sits at the page's start.
- **The carrier.** The agent compared `<span></span>`, `<div></div>`, a class-bearing span, an
  empty link, and `&nbsp;`. `<div></div>` is the only one that is an HTML section Obsidian
  indexes, draws 0 pixels high, and scrolls to with the next block at the top of the view
  (offset 0). The span forms leave a 24-pixel offset, and `&nbsp;` draws a blank line.
- **Placement** (`src/book_ocr/render/block_ids.py`, used by `render_units` in
  `src/book_ocr/render/prose.py`):
  - A page anchor always sits on a carrier written just before the page's first block.
  - A numbered item's id still follows the item and names its last section, so a followed
    table reference still highlights the table.
  - When that section already carries an id, or the item rendered nothing, the id gets a
    carrier where it stands, never the previous item's section.
  - Anchor names are unchanged. The catalog, links, page map, projection, and package read the
    same names, and they read only `^name` lines, never the carrier.
  - The alternative of moving page anchors onto the page's first block as trailing ids was set
    aside. It needs a parser of each unit's Markdown sections, fails on HTML and math first
    blocks, and still needs a carrier where that block has its own id.
- **Validation** (`src/book_ocr/validate/block_ids.py`, check `unindexed-block-anchor`). The
  check fails an id line that follows another id line, an id line with nothing above it, and a
  page anchor, including the `-note-N` form, that is not on a carrier. On the previous render of
  the target scan it reports 392 replaced ids, the same 173 table, 154 figure, 41 subsection, 17
  page, 4 section, and 3 equation ids the app dropped, and 1,847 page anchors off their carrier.
  The app filed 1,830 of those on the previous block and dropped the other 17. A vault rendered
  before this change fails validation; the release notes say to render it again.
- **Harness changes** (scripts/obsidian-harness):
  - A page anchor counts as landed when Obsidian files it on its carrier. The evidence adds
    the first line the reader sees.
  - The new item kind `page-anchor` follows a page link from another note.
  - New plants: P16, a page anchor without a carrier, must fail; P17 must pass; P15, the valid
    twin of P14, a figure that ends a page before a carried page anchor, must pass. The planted
    note moved to `plant-note.md.in`, and its pages open on carriers as rendered notes do.
  - Each planted failure names the evidence it must show. A run found the bad-Turtle plant
    "failing" by a 60 s timeout, so a failure for another reason no longer counts.
  - The harness answers Obsidian's first-open trust dialog, as a person does. That dialog had
    covered the screenshots of the plugin sessions. The first fix loaded the plugins twice and
    broke V04-V06; the harness now enables only what Obsidian has not loaded.
  - The vault opens in reading view by default.
  - A run of a subset of sessions no longer replaces the committed verdict file. A partial run
    had overwritten record 0064's committed file; the file now holds this record's full run,
    and record 0064's run stays beside its run under `$DATA_DIR`.

## Acceptance evidence

Status: **accepted** on 2026-12-05.

What ran: on 2026-12-05, on the RTX PRO 3000 Blackwell laptop host, CPU only (render uses no
GPU), `book-ocr render` re-rendered the same run as record 0063 with `--page-fallback`. That is
the 2026-12-01 full run of the target scan, its structure rebuilt for record 0061, with no
recognition rerun. It ran in each of the four profiles, at about 164 s and 495 MB each. Then
`book-ocr validate`, `corpus-graph` with the planted companion, `validate-corpus`,
`book-ocr project`, and `make book-obsidian-harness` ran. The harness used Obsidian 1.15.1 with
the four pinned plugins, network off.

| Gate | Result |
| --- | --- |
| Planted ids attach to their intended block under Obsidian's rule | `tests/recovery/test_block_ids.py` applies the measured rule to a planted note. Pages open with a running header, a figure that ends its page, a numbered heading, and an item that rendered nothing; one paragraph carries two ids. Every page anchor names its carrier, the heading carries `^sec-1-2`, the figure its own id, and the second id and the unrendered item's id their own carriers. The three renderer tests and the clean-validation test fail on the previous renderer |
| Validation flags a planted misplacement | The same file: a note in the previous layout gives the three findings (no block above, replaced, off carrier). A vault in the new layout gives none. In the app, plant P16 (no carrier) fails with `page_anchor_lands_on_page: false`, and P17 passes |
| No id missing, no page anchor on the previous page's block | Anchor audit in each of the four profile vaults: 3,897 ids, 0 missing from the block index (392 before), 1,847 of 1,847 page anchors on their carriers (0 before), 0 links to a dropped id (729 before) |
| A17 and V01 pass in the app | Both pass. The evidence link to `^p1005` is filed on its carrier, and the first line in view is the page's first block (line 82; the anchor is on line 80). The screenshot shows page 992's header at the top of the view. Before, it highlighted the previous page's running header. Overall, 30 of 31 items agree; A11 differs as recorded; V11 is judgement |
| Projection citations still resolve | `book-ocr project` on the run: 853 documents, 13,611 citations, 0 unresolved in the re-rendered core vault. The vault has 0 `unindexed-block-anchor` findings; the previous render had 2,239 |
| Nothing else changed | All 853 content notes differ from the previous render only in id lines and carriers. The file set is identical. References are unchanged (8,684 resolved, 2,483 ambiguous, 1,606 unresolved). Each profile vault validates with 0 findings and the 7 known warnings; the corpus validates with 2 books, 0 hubs, 1,073 pages |
| Plants | All 17 get their expected verdict, each failure with its own evidence |
| Release notes | `docs/releases/unreleased.md`, "Block ids Obsidian indexes" |
| `make ci` | See Handoff |

The verdicts are in `samples/aerospace-engineering/obsidian-harness-verdicts.json`, bound to the
re-rendered vaults' digests. The committed checklists keep their verdicts until the release
build's rerun.

What would overturn it: an Obsidian release that files a block id differently. The harness
plants P14-P17 and the anchor audit would show it on the next run. A render that writes an id
the validation check reports.

## Handoff

- Before: 5 tasks (agent lane 3, human lane 2; CLEAR 3, HUMAN-GATED 2).
- After: 4 tasks (agent lane 2, human lane 2; CLEAR 2, HUMAN-GATED 2). Removed
  `book-vault-block-anchors` and its id from `book-ocr-release` and
  `book-concept-locator-navigation` `Requires`. `stage-1-finalization` step 1 no longer names
  it. The finalization rerun of both checklists still runs on the release build.
- Capabilities affected: `scanned-book-recovery` (anchor placement and a new validation check).
  It stays `planned` until the release.
- Evidence beside the runs under `$DATA_DIR`: the re-rendered profile vaults, companion, corpus
  vault, and projection with their logs and render script; the citation check; the placement
  and carrier probe vaults; the harness runs with screenshots.
