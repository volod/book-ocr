# 0063 -- book-ontology-vault-review

## Work contract

```markdown
#### book-ontology-vault-review

Mechanical checks prove that the profiles parse and the links resolve, and the agent checks
that each accepted assertion says what its cited text says. Only the operator working in
Obsidian with the plugins can judge whether the concept notes, taxonomy hubs, and graph help a
reader understand the book's domain and move through it.

- Serves: `pdf-source-ontology` -- [Book knowledge graph and domain taxonomies](../design/spec.md#book-knowledge-graph-and-domain-taxonomies)
- Agent status: HUMAN-GATED
- Dependencies: Agent support: render the release vault of the target scan in each
  [ontology profile](current/book-recovery/structure-and-rendering.md#obsidian-ontology-profiles),
  prepare a [corpus vault](current/book-recovery/source-ontology.md#cross-book-corpus-graph)
  with a second processed book, audit a seeded sample of accepted concepts, aliases, and
  relationships against their cited spans, re-render those vaults after the note boundaries of
  [record 0059](records/0059-scanned-book-recovery-book-note-boundary-continuity.md) and the
  chapter headings of
  [record 0060](records/0060-scanned-book-recovery-book-chapter-heading-recovery.md) and redraw
  the checklist on their new digests, measure the
  [recognition cross-check](current/book-recovery/uncertainty-and-review.md#recognition-cross-check)
  flags on a seeded sample against the scan, and draw the plugin-view checklist. Human step that
  gates completion: the operator follows the [Obsidian review guide](../guide/obsidian-review.md)
  with the recorded plugin versions and records a verdict per checklist item.
- User-visible outcome: a recorded verdict that the ontology views work as navigation and audit
  tools in the operator's Obsidian, with each failed item turned into a fix under its owning task
  or a new task in this group.
- Scope boundary: in scope -- the plugin views named in the guide, the corpus hubs, and the
  agent's assertion audit and flag measurement. Out of scope -- deciding the whole mapping
  queue, and any plugin feature that sends note text to a service.
- Data and artifact paths: the profile vaults and corpus vault under `$DATA_DIR`; the checklist,
  plugin versions, and verdicts committed under `samples/<book-slug>/` without page content.
- Execution path: the agent prepares the vaults, audits, and checklist; the operator works the
  checklist in Obsidian.
- Human step: open each profile vault, work the checklist, and record a verdict per item.
- Acceptance gates: every item carries a verdict bound to the vault digests and plugin versions;
  sampled accepted assertions match their cited spans; the cross-check stays on by default only
  if at least one flag in ten on the sample is a confirmed recognition or mapping error;
  failures route to fixes and their checks rerun.
- Documentation target: [Book recovery](current/book-recovery.md) and the
  [Obsidian review guide](../guide/obsidian-review.md).
```

## Implementation and decisions

- **Who checked.** On 2026-12-05 the owner reported that their review in Obsidian had gone as
  far as it could, and asked the agent to double-check the checklist and, where an agent cannot
  check an item, to open research into how it could. This follows the standing delegation of
  human-lane checks the agent can make. No Obsidian is installed on the agent's host, and
  installing or running a plugin's code there was not permitted. The agent read each plugin's
  published source instead and applied the rule the plugin applies when it reads the vault.
  What the app shows on screen (rendering, the plugin panels, the graph's layout) stays
  unobserved; `book-obsidian-app-harness` is the research task for an agent-run app check of
  both Obsidian checklists.
- **Vaults re-rendered.** A copy of the 2026-12-01 full run of the target scan (1,067 pages,
  structure rebuilt with this branch on 2026-12-05 for record 0061; no recognition rerun) was
  rendered in each of the four profiles with `--page-fallback`, the planted companion book in
  `core`, and a corpus vault of the two. Every vault validates with 0 findings (7 warnings, the
  folio and scan-condition warnings); the corpus validates with 2 books, 0 hubs, 1,073 pages.
  Each render took about 167 s on the CPU. The checklist was redrawn with the same script and
  seed 0. The seeded concepts are the same five as before, because the concept set and its ids
  did not change.
- **Plugin versions.** The store now serves Tag Ontology 0.14.6 (the guide named 0.14.5) and
  Ontomark 0.9.0 (the guide named 0.6.0); Open Ontologies is still 0.1.4. Each reads the keys
  the profiles write: Ontomark's front-matter reference is unchanged in 0.9.0. The guide and the
  design table now name the versions checked.
- **How each item was checked.** The script `view_checks.py` beside the run evidence:

  | Item | Rule applied |
  | --- | --- |
  | V01, V03 | YAML front matter parses, keys present, every property a scalar or a list of scalars (what the Properties panel and Bases read); every wikilink and Markdown link resolves to its file and block anchor |
  | V02 | Links from every concept note, front matter and body, to content notes |
  | V04, V05 | Tag Ontology's `validate()` (`packages/tag-ontology/src/core/validate.ts`, shared by the plugin and its CLI): shape, unknown and self references, broader cycles, names, collisions, descriptions, placement |
  | V06 | `ontology/book.ttl` parsed with rdflib 7.6.0 |
  | V07 | Open Ontologies' `INLINE_FIELD` (`src/mapper/mapper.ts`): a whole line `key:: [[target]]`; targets resolved as Obsidian does, by path then unique name |
  | V08, V09 | Ontomark's keys: `type` of `class`, `individual`, or `property`; relations as quoted link lists that resolve |
  | V10 | The corpus index's book links and hubs |
  | V11 | Index locators per concept, mapped or not; a seeded sample of 20 concepts read for noise |

- **Recognition cross-check, measured.** The queue of the run copy was rebuilt with
  `book-ocr review-queue build --cross-check` (124 s): 4,012 flags (2,425 index-term-absent,
  1,476 mapping-gap, 66 acronym-expansion, 45 near-miss). The stratified sampler of record 0049
  drew 33 with `random.Random(0)`. The agent read each against the scan: the folio on each
  target page, the index line, and the scan where the text alone did not settle it.

  | Reason | Sampled | Confirmed | Rejected |
  | --- | ---: | ---: | ---: |
  | Mapping gap | 11 | 8 | 3 |
  | Index term absent | 18 | 1 | 17 |
  | Acronym expansion | 2 | 0 | 2 |
  | Near miss | 2 | 0 | 2 |
  | Total | 33 | 9 | 24 |

  The eight confirmed mapping gaps cite printed pages the scan holds: three folios the structure
  fitted rather than read (two seen printed on the scan, the third between read neighbours), and
  five read folios the locator mapper cannot link (two of them listed as ambiguous). The three
  rejected ones fall in the scan's missing pp. 527-565.
  The confirmed index-term-absent flag is a locator attached to the wrong heading. Every
  rejected index-term-absent flag lands on the right page (folio checked) whose text holds the
  term in other words, inside a figure legend kept as image, or as a two-letter label the matcher
  skips. The near misses reproduce a typo the book prints, and the acronym flags an
  inconsistency the book prints. None of the 33 is a recognition misreading.
- **Cross-check default: stays opt-in.** 9 of 33 (27%) clears the spec's floor of one in ten,
  so the spec does not force it off. It stays opt-in anyway: every confirmed flag is a mapping
  defect now routed to a fix, and once those land the dominant reason, index-term-absent (60%
  of flags), stands at 1 in 18 on this sample, below the floor. A different scan, or a reading
  engine that loses words, could change both rates.
- **The mapping-gap flags, all of them.** Of the 1,476: 318 cite pages the scan lacks, 224
  pages it holds twice, 4 labels that are not page numbers, 721 pages whose folio was fitted
  (the page map labels them), and 209 read folios. Of those, 88 are listed as ambiguous folios,
  and 121 fail at a seam: the page catalog targets a note by its page anchor, but the projection
  locates none of that page's blocks in that note. The page is split across notes. For example, printed
  836 is read on PDF 849. The catalog points at the note for PDF 847-849, and the projection's
  locations for that note hold PDF 847 and 848 only.
- **Routed.** Two required agent tasks in the `pdf-source-ontology` group:
  `book-concept-locator-navigation` (locators link pages the page map holds, and link the vault
  note's page anchor so the graph reaches passages) and `book-index-entry-attribution`
  (sub-entries of a heading without locators, or of a hyphen-wrapped heading, attach to the
  previous heading). One optional research task, `book-obsidian-app-harness`.

## Acceptance evidence

Status: **accepted** on 2026-12-05, with V11 failed and routed; its rerun is an acceptance gate
of the two routed tasks.

| Gate | Result |
| --- | --- |
| Every item carries a verdict bound to the vault digests and plugin versions | `samples/aerospace-engineering/ontology-view-checklist.json`: 10 pass, 1 fail; digests of the four profile vaults and the corpus vault; Tag Ontology 0.14.6, Open Ontologies 0.1.4, Ontomark 0.9.0 by source revision; `reviewer: agent`; no Obsidian version, since no app ran |
| Sampled accepted assertions match their cited spans | Record 0049's assertion audit (9 concepts and 3 relationships agree with the scan) stands: the concept and relationship set is unchanged. The V11 sample adds two concepts whose index locators belong to neighbouring headings, an attribution fault in locators, not in the accepted assertion |
| Cross-check default | 9 of 33 confirmed; stays opt-in, as decided above |
| Failures route to fixes and their checks rerun | V11 to `book-concept-locator-navigation` and `book-index-entry-attribution`, each of which reruns V02 and V11 on a re-rendered vault |

V01-V10 in figures: 1,382 concept notes, flat properties, 0 broken links; 1,375 of them link
only index pages (V02 passes as worded and feeds V11); the tag dictionary has 1,383 entries and
no issue of either severity, in one level under `bocr/native` since no mapping is accepted;
the Turtle parses to 7,618 triples and 1,966 SKOS concepts; 396 typed relation lines, all read
by the plugin's rule and all resolving; Ontomark sees 1,382 concept classes and 584 individuals
with 584 quoted relation links, all resolving; the corpus index links both books, and no hub
exists. V11: of 6,354 index locators 4,878 open their PDF page and 1,476 are unmapped, about
1,150 of them into pages the scan holds; 18 of the 20 sampled concepts are domain terms, and two
carry sub-entries of neighbouring headings.

What would overturn these: Obsidian or a plugin version that reads the same files differently.
The plugin rules above were read from source on 2026-12-05.

## Handoff

- Before: 3 tasks (agent lane 0, human lane 3; HUMAN-GATED 3).
- After: 5 tasks (agent lane 3, human lane 2; CLEAR 2, RUN NEEDED 1, HUMAN-GATED 2). Removed
  `book-ontology-vault-review`. Added `book-obsidian-app-harness` (optional, research),
  `book-concept-locator-navigation`, and `book-index-entry-attribution`. The final release
  `book-ocr-release` now requires the two fixes, so the tagged build carries them and passes
  V11. `stage-1-finalization` steps are updated.
- `pdf-source-ontology` stays `planned` until the release.
- Evidence beside the run under `$DATA_DIR`: the four profile vaults, the corpus vault, the
  redrawn checklist and its local companion, `view_checks.py` and its output, the rebuilt queue
  and the 33-flag sample with verdicts, and the scan crops the agent read.
