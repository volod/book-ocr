# 0058 -- book-vault-obsidian-acceptance

## Work contract

```markdown
#### book-vault-obsidian-acceptance

The validator proves links resolve on disk. Only the operator's Obsidian shows whether a PDF
page link opens the right page, whether LaTeX and HTML tables render, and whether the navigation
works; that installation is the operator's. Whether a passage, formula, table, or figure says
what the scan says is a transcription judgment the agent makes beforehand.

- Serves: `scanned-book-recovery` -- [Scanned book recovery](../design/spec.md#scanned-book-recovery)
- Agent status: HUMAN-GATED
- Dependencies: Agent support: publish the release vault and a mixed-PDF sample with synthetic or
  operator-supplied source material; audit a seeded sample of passages, formulas, tables,
  figures, and on the mixed sample the native and OCR text continuity, visual placement, and
  ontology anchors against their source pages; write the app checklist bound to the vault digest.
  Human step that gates completion: the operator works the app checklist in their recorded
  Obsidian version -- PDF page links and their fallback, embeds, display and inline math,
  Markdown and HTML tables, previous/next and contents navigation, resolved cross-references,
  and uncertainty markers.
- User-visible outcome: a recorded verdict that the vault works as a reading and auditing tool in
  the operator's Obsidian, with each failed check turned into a fix under its owning task or a new
  task in this group.
- Scope boundary: in scope -- the app checklist, the agent's content audit, and the recorded
  verdicts. Out of scope -- resolving the review queue, and restyling the vault beyond what a
  failed check requires.
- Data and artifact paths: the published vault; the checklist and verdicts committed under
  `samples/<book-slug>/` without page content.
- Execution path: the agent draws the seeded samples, audits the content, and writes the
  checklist; the operator works the app checklist in Obsidian.
- Human step: work the app checklist and record a verdict per item.
- Acceptance gates: every item carries a verdict bound to the release vault digest; confirm the
  PDF page-link form or its fallback in the recorded Obsidian version; the content audit reports
  paragraph continuity, table captions and cell values, formulas, and figures against the
  source, and on the mixed-PDF sample OCR and native text continuity, visual placement, and
  ontology assertions against their spans. Route failures to fixes and rerun affected checks.
- Documentation target: `docs/impl/current/book-recovery/full-run-evidence.md` and the usage guide
  `docs/guide/usage.md`.
```

The owner chose a full re-run on the CUDA development host using the branch code, not the
release-candidate build. The final release will pin what this check and its fixes accept.

## Implementation and decisions

- **CUDA engine.** MinerU's bundled llama.cpp builds only Vulkan and CPU backends. The new
  `mineru-standard-cuda` candidate reads with the same MinerU 4.2.3 through vLLM 0.30.0 and Torch
  small models, using the `mineru-cuda` environment. Its profile is
  `samples/aerospace-engineering/mineru-standard-cuda.yaml`. FlashInfer needs a CUDA 12.9 or
  newer toolkit at `CUDA_HOME` on sm_120. The usage guide gives the install and run steps.
- **Shared local server.** Starting vLLM in each page's process took about 25 s of a 32 s page,
  about 10 h for the book. A `Smoke.server` may now be a `LocalServer`: a server from the
  candidate's own environment, started once per batch on a free loopback port and stopped with
  its whole process group (`src/book_ocr/survey/local_server.py`). The pipeline adapter and the
  survey smoke share one dispatcher with the Docker vLLM path. Tests are in
  `tests/recovery/test_local_server.py`; they cover a real fake server's lifecycle, its children,
  early exit, the load timeout, and every page of a batch reaching one server.
- **Folio breaks in the report.** A19 asked the owner to read the folio-break conflicts in
  `metadata/processing_report.md`, but the report only counted structure conflicts. The conflicts
  were only in `document_structure.json`, which Obsidian does not open. Validation now adds one
  warning per folio break (`src/book_ocr/validate/check.py`, the `FOLIO_BREAK` kind constant).
  Regression test: `test_each_folio_break_is_listed_in_the_processing_report`, which failed before
  the fix.
- **Checklist.** Redrawn against the new vault with the same seed and pages. Where a heading splits
  a page across notes, the item anchors the continuation that holds the feature: A05
  `p0786-note-903`, A08 `p0965-note-1111`, A14 `p0735-note-843`. Two items the task names were
  missing and are added, drawn with seed 0: A20, the page-image fallback link, on PDF 525; and A21,
  a formula below the validity bar with its scan crop, on PDF 795. The vault has no `[!...]`
  marker because the queue is empty: MinerU reports no confidence. A21 is therefore the vault's
  visible uncertainty. 21 items, digest `9213c912...`.

- **Page labels (A01).** The owner's first verdict failed A01: the page link was labelled
  `PDF 69-69, printed 52`, and the scan shows 52. The link reached the right page; the label led
  with the wrong number. Front matter, roman pages, and unnumbered plates have the same problem.
  Decision: identity stays on the PDF page (`^pNNNN` anchors, note file names, page images,
  `#page=` targets), because the scan repeats folios (PDF 1047-1067 are printed 84-104 a second
  time) and leaves pages unnumbered. Every label a reader sees gives the book's page first and
  the PDF page beside it: `p. 52 (PDF 69)`, `pp. 52-53 (PDF 69-70)`, `p. v (PDF 6)`,
  `front matter 3 (PDF 3)`, `unnumbered (PDF 18)`, and `front matter 1 to p. vi (PDF 1-7)`
  across numberings. That covers the navigation link, the contents entries of later parts, the
  figure, table, and equation lists, the figure source-page link, the page-image link
  (`scan p. 52`), and the concept notes' evidence links (`src/book_ocr/structure/page_labels.py`).
  The review markers keep `pNNNN` in their hover title, because marker syntax is an export
  contract. Tests: `tests/recovery/test_page_labels.py`.
- **Content digest.** After the re-render `metadata/render.json` hashed the same as before: it
  records the run, the options, and the file names, not their contents. A verdict bound to it
  would not show which vault was checked. The checklist now carries a `vault_digest` over every
  file's content and states the method in `digest_method`.
- **File names and the page index (owner review, round 2).** The owner found the vault hard to
  navigate by the printed book: note names mixed `chapter-`, `section-`, and `subsection-`
  slugs, carried a PDF range only when a node was split, and the scans and review crops were
  named by PDF page alone. Decision: one pattern for every browsable name, part of the book,
  section number, title, book pages, then PDF pages
  (`0659_ch17_17-1-1_electro-optical-observation-payloads_p500-503_pdf551-554.md`,
  `source/pages/pdf0552_p501.png`, `review/pdf0795_p778_b0012_formula.png`,
  `assets/ch17_observation-payloads/pdf0552_p501_0003_figure_17-5.png`), in
  `src/book_ocr/render/file_names.py`. `05_Pages.md` maps every book page to its PDF page, note,
  and scan. `ontology/Ontology_records.md` lists the JSON records Obsidian hides, since the owner
  read the folder as empty. Anchors and `#page=` targets keep the PDF page; the review queue's
  crops keep their names, which the queue reads. Tests: `tests/recovery/test_vault_names.py`.
- **Duplicated scan pages.** The page index shows printed 494-526 twice. PDF 545-577 are
  pixel-identical copies of PDF 511-543, and printed 527-565 are absent from the scan, as the
  folio-break warnings say. A09 (PDF 552) sits on one of the copies; its table renders the same.
  This is a defect of the source PDF, reported to the owner, not a recovery fault.
- **Scan and book defects (owner review, round 3).** The owner asked that scan and book defects
  be handled the general way: deliver the best reading, and mark duplicates, missing pages,
  misplaced chapters, blank or black pages, and fragments explicitly, so a reader is not misled.
  Decision: one defect layer at render time (`src/book_ocr/render/scan_defects.py`, wording in
  `defect_notes.py`). It finds duplicate pages by text overlap, printed pages no page carries,
  contents chapters inside a gap or with no recognized heading, out-of-order and repeated folios,
  and blank, dark, partial, and turned pages. A note opens with a warning or info callout, and
  `05_Pages.md` gains a scan-condition summary, a condition column, and a row per gap. Nothing is
  dropped or reordered. Cases designed but not yet detected (spreads, cut edges, hard-to-read
  pages, printer-skipped numbers, misplaced sections, foreign inserts, references into gaps, and
  duplicates in the corpus projection) are listed in
  [scan and book defects](../current/book-recovery/scan-defects.md#designed-not-yet-detected).
  Tests: `tests/recovery/test_scan_defects.py`.
- **Skipped numbers and headings out of order (owner decision, round 3).** The owner asked for
  printed numbers the printer skipped and misplaced sections before the final release, and for
  the defects in the KN package as a task. Built in `src/book_ocr/render/sequence_defects.py`:
  a folio gap is skipped numbers (an info callout and a `skipped numbers` Pages row) only when no
  scan page lies between its sides, the contents lists nothing inside it, and the text runs on
  across it; otherwise it stays missing. A numbered heading outside the longest increasing run of
  section numbers in scan order is marked out of the book's section order, worded with both
  causes (a page out of place, or a chapter outline or table read as a heading), since on the
  target book most are the latter. Opened `book-package-scan-defects` in the agent lane: the
  specification amendment first, then one scan-condition record in the projection and package.

- **Verdicts (round 4).** The owner decided on 2026-12-04 that the app checklist is a mechanical
  check that a feature is present on a page, and asked the agent to work it and to raise any
  issue. The agent checked each item against the vault files bound by the digest: link targets
  and anchors, the folio on each linked PDF page, MathJax 3 TeX structure (balanced braces,
  environments, `\left`/`\right`, known commands), HTML and Markdown table structure, PNG embeds,
  and next/previous reciprocity over the whole vault; it compared the sampled formulas and
  figures with the scan by eye. A MathJax install to render the formulas was not permitted on
  this host, so rendering rests on the structural check. The `#page=` link form rests on the
  owner's own round-1 check in Obsidian 1.15.1. All 21 items pass. The owner decided the three
  issues raised:
  - Paragraph splits at note boundaries (190 of 447 mid-sentence page breaks) become
    `book-note-boundary-continuity`, required by the final release.
  - Unrecognized chapter headings (16, 20, 22, 28; chapter 30 filed under 29) and outlines or
    table rows read as headings become `book-chapter-heading-recovery`, required by the final
    release.
  - A11 was drawn on a margin icon with no printed caption; the embed shows that region. It
    passes with a note, and margin icons extracted as figures are a stated limitation.
  - Routed without a decision: the same A21 note tags printed (25-2) and (25-3) as `[5]` and `25`
    with no marker, a silent misreading added to `book-silent-misreading-routing`.

## Acceptance evidence

Status: **accepted** on 2026-12-04.

| Gate | Result |
| --- | --- |
| Release vault | Full CUDA run of all 1,067 pages on 2026-12-02 on the RTX PRO 3000 Blackwell laptop. Stages: 6,402 of 6,402, none failed, in 3 h 00 min. GPU stage: `layout`, at most 6,216 MiB. Vault: 1,175 content notes, 698 figure assets, 1,435 concept notes. Validation: 0 findings, 7 warnings ([evidence](../current/book-recovery/full-run-evidence.md#cuda-run-of-the-branch-code-2026-12-02)) |
| Engine equivalence | Six frozen-pilot pages from the same renders: the CUDA shared-server reading differs from the Vulkan reading in 13 of 10,498 tokens, all quote style or LaTeX macros, no word ([comparison](../current/book-recovery/tool-selection.md#mineru-standard-on-a-cuda-host)) |
| Content audit | Seed 0: 14 of 15 blocks agree with the scan. Every formula, the table's 85 cells, and its caption agree. One fault: `Chaps,` for `Chaps.` on PDF 729 |
| Paragraph continuity | Of 447 mid-sentence page breaks, 147 join in one paragraph and 190 continue in the next note. The rest are figures, tables, or footnotes at the page edge, lists, or rewritten text. PDF 957-958 open a `chapter-29` note inside section 30.4 |
| Mixed-PDF sample | The wheel smoke's native, raster, and mixed controls, as in record 0049. Not rerun on this host |
| App checklist | `samples/aerospace-engineering/obsidian-app-checklist.json`: 21 items bound to the vault content digest `c1c58c47d7e6463795a4c4694820b5c3825da276147b85a7295469a5b2e437ee` (4,491 files, re-rendered 2026-12-04 with page labels, the file-name pattern, and the scan and book defect marks). The local companion with `obsidian://` links and each item's expected page label sits beside the run evidence under `$DATA_DIR` |
| Verdicts | Round 1, 2026-12-03, Obsidian 1.15.1: A01 failed (label `PDF 69-69, printed 52` led with the PDF page), fixed by the page labels above. Round 2, the same day: book-ordered names and a page map (above). Round 3: explicit scan and book defect marks (above). Round 4, 2026-12-04: all 21 items pass, checked by the agent at the owner's decision (above); the method is in the checklist's `verified` field |
| Findings routed | `book-note-boundary-continuity` and `book-chapter-heading-recovery` (agent lane, required by `book-ocr-release`); `book-package-scan-defects` (agent lane); the equation-number misread on PDF 795 in `book-silent-misreading-routing` |
| `make ci` | Passed on 2026-12-04, 738 tests |

## Handoff

- Closed. The plan went from 6 tasks (1 agent, 5 human) to 7 (3 agent, 4 human): this task
  left, and `book-package-scan-defects`, `book-note-boundary-continuity`, and
  `book-chapter-heading-recovery` entered. `book-ocr-release` now requires the last two in
  place of this task; `stage-1-finalization` no longer requires it.
- Capabilities affected: `scanned-book-recovery` (vault page labels, names, page index, and
  defect marks) and `kn-event-horizon-integration` (the package defect record, planned).
- A fix that changes the vault re-renders it in place, rebinds the checklist, and re-verifies
  the items whose notes changed.
