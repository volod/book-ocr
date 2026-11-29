# Hybrid PDF Recovery

## Work contract

```markdown
#### book-hybrid-pdf-recovery

A single PDF can combine native paragraphs, scanned inserts, and visual assets. A document-wide
OCR switch can lose a scanned region as soon as some native text is present.

- Serves: `scanned-book-recovery` -- [Mixed PDF recovery and visual assets](../design/spec.md#mixed-pdf-recovery-and-visual-assets)
- Agent status: CLEAR
- Dependencies: The paired native, raster, and mixed fixtures and the region readings from the
  [local PDF recognition evaluation](current/book-recovery/pdf-recognition.md). Use the existing
  ledger, coordinate transforms, and vault asset paths as the integration points.
- User-visible outcome: the same standalone command and API recover mixed PDFs into ordered,
  reviewable text and visible illustrations with links to their source pages.
- Scope boundary: route native text and OCR by page and region, reconcile duplicate and disputed
  readings, and keep the original raster-only workflow covered. Publish native images and
  source-region crops for scanned, vector, and composited visuals with captions and provenance.
- Data and artifact paths: `src/book_ocr/inventory.py`, `src/book_ocr/stages/`,
  `src/book_ocr/ledger/`, `src/book_ocr/render/`, and synthetic fixtures under `tests/recovery/`.
- Execution path: run mixed pages through the normal API and CLI, interrupt and resume recovery,
  publish the vault and corpus, and check the source links and coordinates.
- Acceptance gates: `make ci` is green. Fixture text and order match ground truth, overlapping
  native and OCR text appears once, hidden corrupt text cannot displace the visible reading,
  and every page and unresolved region is accounted for. Captions and visual placements match
  ground truth, including scanned, raster, vector, and rotated cases. Links, embeds, and
  projection offsets validate, and publication after resume reproduces the clean outputs
  under the same inputs.
- Documentation target: [Pipeline and resume](current/book-recovery/pipeline-and-resume.md)
  and [Structure and rendering](current/book-recovery/structure-and-rendering.md).
```

## Implementation and decisions

The hybrid sample profile runs `render`, `hybrid`, `blocks`, and `resolve` through the
standalone CLI and the library. The stage records native text, extraction-only text, suspect
text, visible OCR, and visual proposals against the rendered page. The merge retains agreeing
and conflicting readings in one block. Partial matching OCR and extraction-only native
text remain audit evidence. Letter and technical disagreements between visible readings
use the review overlay. Suspect text under later paint cannot displace the OCR reading.

Tesseract is a local CLI dependency for this profile. The sample uses English data and needs
no GPU or model-server lease. A missing language leaves native text available and records the
OCR error and unread regions. Existing configured recognition stages remain available for
the provisional handbook profile and the release comparison.

Visual assets reuse decoded native pixels after full-patch equality. The same embedded image
placed under a vector stroke becomes a source crop, as do scanned, vector, and rotated
examples. Figure placement and caption links are recorded by the existing vault publisher.
Competing captions and clipped visual candidates can put an asset in review while keeping
the source image and caption text available.

## Acceptance evidence

Accepted on 2026-11-29. `make ci` passed all 508 tests, formatting, lint, typing, complexity,
shell lint, documentation links, spec-plan integrity, and all 19 schema-family checks.
`make lint-md` and `git diff --check` also passed.

- The normal CLI ran the paired native, raster, and mixed controls from
  `book_ocr.testing.pdf_recognition.write_controls` with Tesseract 5.5.0. All three forms
  recovered the four planted lines in column order and all nine cells of the ruled grid.
- `tests/recovery/test_hybrid_pdf.py` exercised the Python API with a four-page mixed
  fixture. It checked hidden and stale native text, an OCR conflict on a letter and a digit,
  the unavailable-language path, source links, figure boxes and captions, and character
  coverage in the citation sidecars. An interruption during the second page's hybrid stage
  preserved five completed stages. Resume ran the remaining eleven and discarded the
  interrupted attempt. The completed vault and corpus matched the clean publication
  after excluding the run directory and capture identity fields.
- `tests/recovery/test_hybrid_evidence.py` checked partial OCR overlap, competing figure
  captions with a review crop, and native-image reuse for a solid-color image. A separate
  real-CLI run of the mixed fixture published five captioned visuals. Intersection over
  union against the planted placements was 1.0000 for the embedded image and its composited
  repeat, 0.9643 for the vector drawing, 0.9623 for the scanned drawing, and 0.9580 for the
  rotated drawing on a nonzero crop box. Visual inspection verified the composite stroke,
  the caption beneath the scanned drawing, and the rotated placement.

### Supplied scanned handbook

On 2026-11-29, the Intel Core 5 210H CPU host ran
`make book-ocr BOOK_CONFIG=samples/hybrid-pdf/recovery.yaml BOOK_PDF="$book_pdf" BOOK_PAGES="$pages"`.
The source was the 1,067-page aerospace engineering handbook scan, SHA-256
`89101813d4c695e9f992d540e751c4e2f4b80c6550f24d5d23e1a795383cb7c8`.
The selection was all 25 entries in the [frozen pilot](../../../samples/aerospace-engineering/pilot_pages.json).
The run used PyMuPDF 1.28.2, native-resolution RGB renders, Tesseract 5.5.0, and the English
trained data with SHA-256 `7d4322bd2a7749724879683fc3912cb542f19906c83bcc1a52132556427170b2`.

- Recovery took 43.98 seconds. All 100 page stages completed, with 25 OCR routes,
  2,407 OCR proposals, and no engine errors. The title and subtitle on PDF page 4 matched
  the render. The graph on PDF page 350 kept axes, legend, and its printed caption in the
  source crop. Dense index pages 1007 and 1017 yielded 21 and 24 figure candidates,
  including false positives from page texture and rules.
- `make book-ocr-review-queue`, `make book-ocr-structure`, and `make book-ocr-render`
  with page fallbacks published 36 vault content notes and 145 figure assets, eight with
  associated captions. The queue had 1,492 low-confidence entries, including 59 figure
  regions. `make book-ocr-validate` reported zero findings and two warnings. Two ambiguous
  printed references stayed unlinked and 13 pages used a fallback printed-page mapping.
- `make book-ocr-project BOOK_LICENCE=local-only` wrote 35 corpus documents. The citation
  ranges partitioned all 163,278 characters across the 25 selected PDF pages, and all 2,439
  block citations opened a vault anchor. The corpus retained 1,477 markers. The other 15
  were on running headers that remain marked in the vault. `make book-ocr BOOK_RESUME="$run"`
  reused all 100 committed stages and validated the published vault again. Republishing
  the vault and corpus reproduced all 1,848 regular files byte for byte.

This is coverage and publication evidence for the CPU hybrid profile. OCR accuracy and
figure precision for the handbook still require an independent accepted reference. The
pilot transcription and release review remain the gates for adopting a release profile.

## Handoff

The plan moves from 9 tasks to 8, from 5 to 4 in the agent lane and with 4 human-assisted
tasks. The hybrid ledger dependency for `book-source-ontology` is satisfied. The
`scanned-book-recovery` registry entry remains planned through its release gates.
