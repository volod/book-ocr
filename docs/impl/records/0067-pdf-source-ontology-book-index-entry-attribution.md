# 0067 -- book-index-entry-attribution

## Work contract

```markdown
#### book-index-entry-attribution

The index parser hands the sub-entries of one heading to the previous heading when that heading
has no locator of its own, or when it wraps with a hyphen. On the target scan, `Atomic time`
carries the sub-entries of `Attitude (psychological)` and of
`Attitude Determination and Control Sys-` / `tem (ADCS)`, including a sub-entry named
`tem (ADCS)`. `Radiant heat` carries sub-entries of other headings. A Payload Processing
Facility locator takes a page from the next heading's range. In record 0063's seeded sample of
20 concepts, 2 are affected
([record 0063](records/0063-pdf-source-ontology-book-ontology-vault-review.md)).

- Serves: `pdf-source-ontology` -- [Book knowledge graph and domain taxonomies](../design/spec.md#book-knowledge-graph-and-domain-taxonomies)
- Agent status: CLEAR
- Dependencies: none.
- User-visible outcome: each index sub-entry and locator belongs to the heading the book prints
  it under, and a hyphen-wrapped heading is one heading.
- Scope boundary: in scope -- index line grouping for headings without locators, hyphen-wrapped
  headings, and run-on locator ranges. Out of scope -- recognition of the index text itself.
- Data and artifact paths: `src/book_ocr/knowledge/apparatus/index.py`; tests under
  `tests/knowledge/`.
- Execution path: plant the three shapes in the synthetic index; fix the grouping; rebuild the
  target scan's ontology and re-render its profile vaults.
- Acceptance gates: the planted shapes give the expected headings, sub-entries, and locators,
  and each new test fails on the current tree; the ontology ids of unaffected concepts do not
  change. On the target scan, a fresh seeded sample of 20 concepts with sub-entries has none
  misattributed, read against the index lines; rerun V11.
- Documentation target: [Source ontology](current/book-recovery/source-ontology.md).
```

## Implementation and decisions

- **Diagnosis.** On the target scan's index (no indent kept, so its levels are read from case and
  alphabetical order), the three named shapes have two causes:
  - The alphabetical run of capitalized lines drops real headings. The book orders the words
    after the first by its own rules: `Attitude (psychological)` before `Attitude control`, and
    `Payload, of a space mission` after `Payload Processing Facility (PPF)`. A dropped heading
    reads as a sub-entry of the heading above, and so do its own sub-entries. That is the
    "no locator" shape and the PPF locator taken from the next heading's range.
  - A wrapped line is discarded. `Attitude Determination and Control Sys-` named no term, and
    `tem (ADCS)` became a sub-entry of whatever heading came before.
  - `Radiant heat` held `Radiation effect on spacecraft structures`. That line is `Radiation`
    glued to its first sub-entry, dropped from the run because it sorts after `Radiation belts`.
- **Entries over several lines** (`src/book_ocr/knowledge/apparatus/index_wraps.py`, new). Before
  any other reading, an entry's lines are joined into one line. The breaks turn to spaces, so
  every offset holds. An entry continues on the next line in three cases:
  - a hyphen before a lowercase letter (a broken word);
  - a parenthesis that closes within three lines;
  - a pageless line followed by a line that opens with `(` or a dot leader.
  A parenthesis that never closes undoes every join made inside it. `Magnetoplasma (VAS-` stays
  cut off even before a lowercase line. `Span` gained `cuts`, the ranges its text leaves out, so
  a broken word reads whole while evidence and taint still cover both lines. The hyphen is
  dropped before a lowercase letter (the projection's join rule) and kept before a capital
  (`P-POD`).
- **Headings off the run** (`index_case.py`). A capitalized line off the run is a heading in two
  cases:
  - its first word is that of the run heading before or after it;
  - it prints no pages, the next line is lowercase, and it opens with the letter of a run
    heading beside it.
  The second case is a heading the layout engine read out of column order: `Hydrogen` below
  `Hyperspectral Imaging`. Both rules were measured on the whole target index before they were
  kept. Of 313 capitalized lines off the run, the first-word rule takes 38. Read against the index
  lines, 35 are headings, two are headings glued to their first sub-entry (`Day variations in
  length of`, `Radiation effect on spacecraft structures`), and one holds two garbled entries.
  The letter rule takes pageless lines like `Hyperbola` and `Kepler's Laws of Planetary
  Motion`. It leaves `Control methods`, `High Speed Beam Waveguide (HSB)`, and
  `Modules` as sub-entries: each is a sub-entry from another letter with sub-entries of its own.
  The letter rule needs the line to open with its letter, which keeps out lines the engine read
  with a line number (`14 Node`).
- **Boundaries** (`index.py`). A letter heading (`## D`, `## -E-`, or a letter between dashes) ends
  the heading before it. A running `# Index` title does not; it opens many continuation documents.
  Before, `Traite de Dynamique` under `d'Alembert` sat under `Cylindrical orbit`, across `## D`. A
  heading cut off mid-line, or one no label fits (`Anomaly (orbit parameter; See also Mean anomaly,
  ...)`, too many words), now holds its sub-entries as a glued heading does. They no longer pass to
  the heading before, though they name no concept.
- **`vs.`** An abbreviation's full stop no longer makes an index line a sentence, so `vs.
  altitude` and `PRA vs. EPA` are sub-entries. The change is local to the index reader.
  `is_label` is shared with the glossary and term candidates and is unchanged.
- **Rejected.** Marking a rescued heading glued when its second word is lowercase would have
  caught `Radiation effect on spacecraft structures`. But 9 of the 38 first-word rescues are
  real headings of that shape (`Libration points`, `Longitude of perihelion`), so the rule was
  dropped. Splitting such a label at its first word would misname two-word headings. The glued
  label stays a limitation; its sub-entries stay with it.
- **Tests.** `tests/knowledge/apparatus/test_index_attribution.py` plants every shape: the three
  named ones, the out-of-place heading, the three-level sub-entry, `vs.`, the letter and
  running-title headings, the too-long heading, a hyphen before a capital, a three-line see
  clause, and the never-closed parenthesis. The planted-document helpers moved from
  `test_readers.py` to `tests/helpers/planted_source.py`.

## Acceptance evidence

Status: **accepted** on 2026-12-06.

What ran:

- **When and where.** On 2026-12-06, on the NVIDIA GeForce RTX 5050 Laptop host, CPU only.
  Reading the index, rendering, projecting, and the queue use no GPU.
- **Pipeline** (the evidence directory's `render.sh`, record 0066's script with a new output
  directory). It ran on the same input as records 0063, 0065, and 0066: the 2026-12-01 full run
  of the target scan, its structure rebuilt for record 0061, with no recognition rerun. The
  steps:
  - `book-ocr render` re-rendered the four profile vaults with `--page-fallback`, about 167 s
    and 495 MB each.
  - `book-ocr validate` checked each vault; the planted companion, `corpus-graph`, and
    `validate-corpus` followed.
  - `book-ocr project --licence local-only` projected the run.
  - `book-ocr review-queue build --cross-check` rebuilt the queue on a copy of the run (126 s).
- **Measurement.**
  - The ontology was built from one loaded source twice: with the code of the tree before this
    change, from a separate worktree, and with this change. The two records were compared
    concept by concept.
  - The core vault's `ontology/ontology.json` is byte-identical to the second record.
  - Record 0063's `view_checks.py` and record 0066's `locator_checks.py` ran on the new vaults,
    the latter against record 0066's render, queue, and projection.
  - `make book-obsidian-harness` ran as run `index-attribution-20261206` (Obsidian 1.15.1,
    network off).

| Gate | Result |
| --- | --- |
| Planted shapes give the expected headings, sub-entries, and locators | `tests/knowledge/apparatus/test_index_attribution.py`, 4 tests. The named shapes: `Atomic time` keeps only p. 981, `Attitude (psychological)` holds `role in reducing cost`, and `Attitude Determination and Control System (ADCS)` holds its pages and `algorithms`, with no `tem` concept. `Payload Processing Facility (PPF)` keeps only p. 872, and `Payload, of a space mission` holds its range. `Radiant heat` keeps only `transfer`. The tests also plant the other shapes the target index showed, listed under Implementation |
| Each new test fails on the current tree | All 4 fail on `7477d68` (this change's base), each on an assertion, not on an import: the code was imported from a worktree of that commit and the tests from this tree |
| Ontology ids of unaffected concepts do not change | Of the 1,367 concepts in both records, 0 change id. 15 keys leave and 96 arrive (1,382 to 1,463 concepts), each read against its index lines. Eleven are the same heading read whole: `Compton Gamma Ray Observatory` becomes `Compton Gamma Ray Observatory (CGRO)`, and an acronym moved to the next line or a broken word does the same for the rest. `End user, of a space mission` is the `(See Stakeholders)` alias it prints. Three (`Mission Operations Center (MOC) 875`, `Operational Test Bed (OTB) Operator`, `Specular reflection off Earth seen from space 175`) had only locators of a heading the run had dropped. The 85 other new concepts are headings the reader had dropped or broken, such as `Hydrogen`, `Orbit types`, and `Bias` (`vs. noise`) |
| On the target scan, a fresh seeded sample of 20 concepts with sub-entries has none misattributed | Seed 67, `random.Random(67).sample` over the 823 concepts with a sub-entry, sorted by id. Every sub-entry and page of the 20 belongs to the heading the index lines print it under. `Mission design as causes of high cost 392` holds the right sub-entries under a glued label, a limitation below. Locators lost to unread page tails (`.970`, `W26/11-12`) are not misattributions. A first sample (seed 20261206) was drawn during development and used to tune the rules, so it is not acceptance evidence. It found `Hydrogen`'s sub-entry under `Hyperspectral Imaging (HSI)`, `vs. altitude` and `PRA vs. EPA` dropped, and `Sun-synchronous Orbit`'s pages on the next line dropped. All four are fixed and planted |
| Rerun V11 | The sample above is V11's judgement on attribution. The app checklist on the new digests: 33 of 34 checked items agree with their recorded verdicts. A11 differs, as recorded in record 0065, and V11 is judgement. All 17 plants get their expected verdict. A22, A23, and A24 still land on the cited page with the anchor on its carrier. V02 in the app counts 76 concept notes that link only index pages, matching the file check. The verdicts in `samples/aerospace-engineering/obsidian-harness-verdicts.json` are bound to the new vaults' digests. V11 passes |
| `make ci` | Passes: 781 tests, 0 doc-link, spec-plan, or contract findings |

Other effects on the target scan:

- **Ontology.** 1,463 concepts, 85 aliases, 226 relationships, and 396 proposals in review,
  against 1,382, 80, 198, and 352 before. 105 headings change locators:
  - 40 only lose sub-entries another heading prints (`Atomic time` 43 locators, `Payload
    Processing Facility (PPF)` 48);
  - 60 only gain: their own pages from a dot-leader line, or a `vs.` sub-entry;
  - 5 do both.
- **Locators.** 6,656, up from 6,354; 6,085 mapped (752 fitted), up from 5,808. The 571
  unmapped cite a page the scan holds twice (238) or lacks (333). No mapping-gap flag cites a
  page the scan holds once.
- **Flags.** Index-term-absent rose from 2,882 to 3,016, at an unchanged rate of 49.6% of
  mapped locators. Mapping-gap rose from 546 to 571, equal to the unmapped locators.
- **Concept notes.** 76 link only index pages, up from 66: 62 whose every locator the scan
  lacks or holds twice (57 before), and 14 with no locator, made by a cross-reference only (9).
  The rise is concepts that lost a misattributed locator into a page the scan holds (such as
  `Cylindrical orbit`, which held `Traite de Dynamique` p. 199 and keeps its own p. 556 in the
  missing pp. 527-565), and see-also headings recovered whole (`Orbit types`).
- **Projection and validation.** The projection is byte-identical to record 0066's, since the
  shared index parser is unchanged. Each profile vault validates with 0 findings and the 6
  known warnings; the corpus validates with 2 books and 1,073 pages.

What would overturn it:

- a sub-entry in another seeded sample that the index lines print under another heading;
- a rescued heading that the index prints as a sub-entry, beyond the 3 of 38 noted under
  Implementation;
- an id change for a concept whose heading line did not change.

## Handoff

- **Remaining limitations**, in the source-ontology limits:
  - glued labels without a closing preposition (`Radiation effect on spacecraft structures`);
  - a flattened three-level entry attributed to its top heading;
  - sub-entries held out of the ontology under a heading no label fits;
  - page tails the parser does not read (`.970`, `W26/11-12`);
  - one index page recognized with line numbers, whose 42 sub-entries sit under `New-Space
    community`. That last is a recognition defect, out of this task's scope.
  Step 1 of `book-ocr-release-finalization` folds them into record 0049's map.
- **Plan counts.** Before: 3 tasks (agent lane 2, human lane 1; CLEAR 1, HUMAN-GATED 1, RUN
  NEEDED 1). After: 1 task (agent lane 0, human lane 1; HUMAN-GATED 1).
  - Removed `book-index-entry-attribution` and its id from `Requires`.
  - At the owner's request, `book-ocr-consumer-repin` folded into `book-ocr-release-finalization`.
    Its steps, dependencies, and acceptance gates are now steps 4-5 and the consumer gates of the
    one remaining task, which moves to the `kn-event-horizon-integration` group, the capability
    its last gate ships.
  - Capabilities affected: `pdf-source-ontology` and `scanned-book-recovery` are marked
    `shipped`, linked to their current-state pages, at the owner's request. A task serves one
    capability, and the spec-plan check refuses a planned capability no task serves. The final
    tag still carries both, and the remaining task still gates on both checklists.
- **Evidence** beside the runs under `$DATA_DIR`:
  - the re-rendered profile vaults, companion, corpus vault, projection, and queue copy, with
    their logs and `render.sh`;
  - `view-checks.json` and `locator-checks.json`;
  - the harness run `index-attribution-20261206`.
