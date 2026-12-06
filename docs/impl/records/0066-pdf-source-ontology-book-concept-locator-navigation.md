# 0066 -- book-concept-locator-navigation

## Work contract

```markdown
#### book-concept-locator-navigation

A concept note should take a reader to the pages where the book treats the term. On the target
scan it does not do that well enough
([record 0063](records/0063-pdf-source-ontology-book-ontology-vault-review.md), V11). 1,476 of
6,354 index locators say `unmapped`, and about 1,150 of those cite printed pages the scan holds,
which the page map `05_Pages.md` labels. 721 folios were fitted, not read. 121 were read, but
the page catalog targets a note by its page anchor where the projection locates none of that
page's blocks: the page is split across notes. The mapped locators open the PDF page but not the
vault note, so 1,375 of 1,382 concept notes link only the index pages and the graph never
reaches a passage. The recognition cross-check confirms these as mapping errors: 8 of the 11
sampled mapping-gap flags.

- Serves: `pdf-source-ontology` -- [Book knowledge graph and domain taxonomies](../design/spec.md#book-knowledge-graph-and-domain-taxonomies)
- Agent status: CLEAR
- Dependencies: page anchors open their page in Obsidian
  ([record 0065](records/0065-scanned-book-recovery-book-vault-block-anchors.md)), so a locator
  that links one lands on the cited page.
- User-visible outcome: every index locator whose printed page the scan holds once links that
  page's vault anchor (`^pNNNN`) beside its PDF page, a fitted folio says so, and the core graph
  connects a concept to the passages the index cites.
- Scope boundary: in scope -- the printed-page catalog and the projection's page locations for
  split pages, locator mapping through fitted folios marked as fitted, the concept note's
  locator link, and the same lookup for printed page references. Out of scope -- pages the scan
  lacks or repeats (they stay unmapped, worded as the scan-condition layer words them), and
  index attribution (`book-index-entry-attribution`).
- Data and artifact paths: `src/book_ocr/recovery/publication/citations/catalog.py`,
  `src/book_ocr/recovery/publication/projection/`, `src/book_ocr/knowledge/`; tests under
  `tests/recovery/publication/` and `tests/knowledge/`; the re-rendered profile vaults under
  `$DATA_DIR`.
- Execution path: a planted book with a page split across two notes, a fitted folio, a repeated
  and a missing page; fix the seam; re-render the target scan's profile vaults and rebuild its
  cross-check queue.
- Acceptance gates: the planted locators link their page anchors, the fitted one is marked, and
  the repeated and missing pages stay unmapped; each new test fails on the current tree. On the
  target scan, no mapping-gap flag cites a printed page the scan holds once, and the share of
  concept notes linking only index pages falls to the concepts whose every locator the scan
  lacks. Rerun V02 and V11 of `samples/aerospace-engineering/ontology-view-checklist.json` and
  the app checklist's links on the new digests with `make book-obsidian-harness`, so a followed
  locator is checked where the app lands. The projection's references change is listed in the
  release notes.
- Documentation target: [Source ontology](current/book-recovery/source-ontology.md).
```

## Implementation and decisions

- **Which pages a printed label maps to** (`src/book_ocr/recovery/publication/citations/catalog.py`).
  A printed page maps when exactly one page of the scan carries the label, read or fitted. That
  is the rule the scan condition counts a repeat by. A fitted folio is the structure's `gap`
  status: no numeral was read, and the read folios on both sides fix it. Such a folio maps and
  carries `fitted`. A label two pages carry, or that no page carries, stays unmapped.
  - The structure's ambiguous folios no longer block a label the folio series settled on one
    page. A stray numeral elsewhere had claimed it.
- **Where a page opens.** The catalog keeps every note's anchor for each page, with the notes
  that print the page's text first.
  - The vault links the first of them.
  - The projection, the ontology, and a projected page citation take the first anchor whose
    projected text holds the page (`page_target` and `cited_block` in
    `src/book_ocr/recovery/publication/projection/locations.py`).
  - The vault alone cannot tell a cut paragraph's pieces apart. The first target-scan run on
    the committed change left p. 789 unmapped. A paragraph joined across PDF 801-802 is cut at
    the section cap into four notes. The vault opens PDF 802 before the first cut piece, which
    holds none of its text, so the projection refused that anchor.
  - The fallback to the projection's view fixed that run's finding. A planted
    `joined_book` reproduces it (`tests/helpers/locator_book.py`).
  - The vault's own index-note link still opens the first cut piece. Moving it would mean
    writing page anchors per cut piece, which changes anchor names (record 0065's scope).
- **Contracts.** Three records move to `1.1.0`, each with a `fitted` field:
  `book-ocr.references` (`IndexPage`, and a resolved page `PrintedCitation`),
  `book-ocr.ontology` (`IndexLocator`), and `book-ocr.knowledge-graph`. A fitted locator must
  carry its PDF page. The release notes list the schema digests under "Index locators open the
  cited passage".
- **Concept note** (`src/book_ocr/knowledge/vault/locators.py`).
  - A mapped locator links the page's vault anchor, then the PDF page beside it, and adds
    `folio fitted` for a fitted folio.
  - A page the scan holds twice links each copy (`the scan holds p. N twice: ...`).
  - A page the scan lacks says `not in the scan`, as the scan-condition layer words it.
  - `unmapped` remains only for a label one page carries that no note prints; none occur on
    the target scan.
- **App checklist.** None of the 21 app items followed a concept-note locator; A17 follows an
  evidence link to the index page. Three `page-anchor` items now follow one:
  - A22, a seeded fitted locator.
  - A23, a seeded read locator into a page split across notes.
  - A24, the p. 789 locator this record fixed.

## Acceptance evidence

Status: **accepted** on 2026-12-06.

What ran:

- **When and where.** On 2026-12-06, on the NVIDIA GeForce RTX 5050 Laptop host, CPU only.
  Render, ontology, projection, and the queue use no GPU.
- **Pipeline** (the evidence directory's `render.sh`). `book-ocr render` re-rendered the four
  profile vaults with `--page-fallback`, from the same run as records 0063 and 0065: the
  2026-12-01 full run of the target scan, its structure rebuilt for record 0061, with no
  recognition rerun. Each profile took about 175 s and 495 MB. Then `book-ocr validate`, the
  planted companion and `corpus-graph`, `validate-corpus`, and `book-ocr project --licence
  local-only` (75 s). Last, `book-ocr review-queue build --cross-check` on a copy of the run
  (125 s).
- **Measurement.** A locator script compared these against record 0065's vaults and
  projection and record 0063's cross-check queue. The view checks of record 0063 and
  `make book-obsidian-harness` (Obsidian 1.15.1, network off) ran on the new vaults.
- **Two passes.** The first pass, on the committed change, found p. 789. The figures below
  are from the second pass, with the fix.

| Gate | Result |
| --- | --- |
| Planted locators link their page anchors, the fitted one is marked, repeated and missing pages stay unmapped | `tests/knowledge/vault/test_locator_navigation.py` and `tests/recovery/publication/citations/test_page_targets.py`. In the `locator_book` plant, p. 10 (read), p. 11 (fitted, `folio fitted`), p. 12 (split, `^p0003-note-2`), and p. 20 (a settled ambiguous folio) link. p. 13, held twice, links both copies, and p. 14 says `not in the scan`. The references sidecar marks p. 11 `fitted` and leaves 13 and 14 unresolved. In `joined_book`, p. 11 maps to the note that holds its text, and so does the page citation that names it |
| Each new test fails on the tree before the change | All 7 tests from the change, and the 2 updated in `test_links.py`, fail on `1ae85ef` on their behaviour (missing `fitted`, `unmapped`, `p0003` instead of `p0003-note-2`, the mapping-gap list), not on an import. The 2 `joined_book` tests fail on `bdc4f5f` |
| No mapping-gap flag cites a printed page the scan holds once | Mapping-gap flags: 1,476 before, 546 after. 930 cited a page the scan holds once before and 0 after; 224 cite a page it holds twice and 322 one it lacks, both unchanged |
| Index-only concept notes fall to the concepts whose every locator the scan lacks | 1,375 of 1,382 before, 66 after. Those are the 57 concepts whose every locator the scan lacks, and 9 with no locator at all, made by a cross-reference only, whose index line is their only evidence |
| V02 and V11 rerun | V02 (view check): 66 index-only, 0 broken links, against 1,375. V11 judgement, seeded sample of 20 concepts with a mapped locator (seed 20261206): 50 of their 54 mapped locators land on a page whose projected text prints the term. 2 print it on the next page. 2 (staging p. 20, relative motion p. 196) print no form of it, though their folio offset matches their read neighbours. Fitted locators raise an index-term-absent flag at 48% and read ones at 50%, so the rise in that flag (2,425 to 2,882) comes from more locators being checked, not from wrong pages. V11 passes |
| App checklist links on the new digests | `make book-obsidian-harness`, run `locator-navigation-20261206`. 33 of 34 checked items agree with their recorded verdicts. A11 differs, as recorded in record 0065. V11 is judgement. All 17 plants get their expected verdict. A22, A23, and A24 follow a concept note's locator and land on the cited page, with the anchor on its carrier and the page's first block in view. V02 in the app counts 66 concept notes that link only index pages. A17 and V01 pass. The verdicts in `samples/aerospace-engineering/obsidian-harness-verdicts.json` are bound to the new vaults' digests |
| Projection references change listed in the release notes | `docs/releases/unreleased.md`, "Index locators open the cited passage", with the three schema digests |
| `make ci` | Passes: 777 tests, 0 doc-link, spec-plan, or contract findings |

Other effects on the target scan:

- **Projection.** Index pages: 6,068 mapped (743 fitted), up from 5,105, and 571 unresolved,
  down from 1,534. Citations: 8,115 resolved (571 fitted), up from 7,365, and none with reason
  `gap`, down from 572.
- **Vault.** Index-note page links that open furniture only fell from 93 to 2. Both are the
  p. 893 case under Handoff. Resolved page citations rose from 82 to 95.
- **Validation.** Each profile vault validates with 0 findings and the 6 known warnings. The
  corpus validates with 2 books and 1,073 pages.

What would overturn it:

- a mapping-gap flag on a printed page the scan holds once;
- a mapped locator whose PDF page disagrees with its read neighbours' folio offset;
- an Obsidian release that lands a followed page anchor elsewhere (A22-A24 would show it).

## Handoff

- **Remaining limitations**, in the source-ontology limits:
  - The renderer writes a page's anchor where the paragraph that reaches the page starts. So
    p. 893 (PDF 906) opens on the paragraph that begins on p. 892 and runs onto it.
  - p. 789 opens on a cut piece that starts with p. 788's words.
  - Both are anchor placement, outside this task. A reader still lands on the passage that
    holds the cited page.
- **Index attribution** stays with `book-index-entry-attribution`. The two V11 misses may
  belong there.
- **Plan counts.** Before: 4 tasks (agent lane 3, human lane 1; CLEAR 2, HUMAN-GATED 1, RUN
  NEEDED 1). After: 3 tasks (agent lane 2, human lane 1; CLEAR 1, HUMAN-GATED 1, RUN NEEDED 1).
  - Removed `book-concept-locator-navigation` and its id from `Requires` and step 1 of
    `book-ocr-release-finalization`.
  - Capability affected: `pdf-source-ontology`. It stays `planned` until the release.
- **Evidence** beside the runs under `$DATA_DIR`:
  - the re-rendered profile vaults, companion, corpus vault, projection, and queue copy, with
    their logs and `render.sh`;
  - the first pass's logs;
  - `locator-checks.json` (and the first pass's), `view-checks.json`, and the harness run
    `locator-navigation-20261206`.
