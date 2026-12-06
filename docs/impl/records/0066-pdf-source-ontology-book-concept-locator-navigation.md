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

Open.

## Acceptance evidence

Status: **open**.

## Handoff

Open.
