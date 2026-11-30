# Hybrid Scan Visual Precision

## Work contract

```markdown
#### book-hybrid-scan-visual-precision (optional)

On an image-only scan the hybrid profile publishes printed text that OCR did not cover -- dot
leaders, missed index entries, neighbouring-page bleed, and page corners -- as figure candidates.
On the full target scan it proposed 9,770 visuals on 1,057 of 1,067 pages, and an OCR omission
reads as a picture instead of an unread-text marker. The
[audit record](records/0036-scanned-book-recovery-scanned-book-recovery-implementation-audit.md)
holds the measurement.

- Serves: `scanned-book-recovery` -- [Mixed PDF recovery and visual assets](../design/spec.md#mixed-pdf-recovery-and-visual-assets)
- Agent status: CLEAR
- Dependencies: The hybrid visual detection in `src/book_ocr/hybrid/visuals.py` and `ink.py`,
  the [missing-region accounting](current/book-recovery/uncertainty-and-review.md#blank-pages-unread-regions-and-failed-pages),
  and the full hybrid run of the target scan under `$DATA_DIR` for the before-and-after count.
- User-visible outcome: on a scanned page, a region of text-like ink that OCR missed becomes an
  unread-region marker with its crop, and only regions that are illustrations become figure
  assets; native and mixed PDFs keep their current visual recovery.
- Scope boundary: in scope -- text-likeness tests for uncovered ink (line periodicity, glyph
  size, dot leaders), page-edge and bleed exclusion, routing those regions to missing-region
  markers, and synthetic regression pages. Out of scope -- a new OCR engine, layout models, and
  changing the native-image reuse rules.
- Data and artifact paths: `src/book_ocr/hybrid/`, synthetic fixtures in `src/book_ocr/testing/`
  and `tests/recovery/`, and the re-run under `$DATA_DIR/book-ocr/<run-id>/`.
- Execution path: plant an index page with dot leaders, an uncovered text line, a bleed strip, and
  a real drawing; run the hybrid profile; then re-run the stage on the target scan with
  `BOOK_REUSE_FROM` so render stays cached.
- Acceptance gates: `make ci` green. On the planted page only the drawing is a figure and every
  uncovered text region is an unread marker in the vault and queue. The mixed fixtures keep every
  planted visual. On the target scan the figure count falls, every removed candidate is a marker
  or OCR text, and the pilot's labelled graph keeps its crop.
- Documentation target: [Pipeline and resume](current/book-recovery/pipeline-and-resume.md) and
  [Structure and rendering](current/book-recovery/structure-and-rendering.md).
```

## Implementation and decisions

Hybrid stage version 5 checks pages whose paint trace consists of one dominant raster image
and any ignored text. It evaluates the ink in existing figure boxes outside OCR and table
regions. Glyph size, aligned baselines, repeated row spacing, and dot leaders identify missed
print. Corner, gutter, and edge geometry identifies suspect scan borders. The remaining crop
candidates carry forward as figures.

Each reclassified box retains its source coordinates as an empty `unknown` block in the
OCR stream. The existing ledger, review, and vault code publishes its unreadable marker and
source crop. A pass over the ink outside those candidate boxes also looks for small missed
lines. Born-digital and mixed pages use the existing image placement and crop rules.

## Acceptance evidence

Accepted on 2026-11-29.

On 2026-11-29 an ASUS V16 V3607VH with an Intel Core 5 210H ran the CPU-only hybrid
profile across all 1,067 pages of the image-only aerospace engineering handbook scan,
SHA-256 `89101813d4c695e9f992d540e751c4e2f4b80c6550f24d5d23e1a795383cb7c8`.
It reused native 150 dpi RGB renders from the [version 4 baseline](0036-scanned-book-recovery-scanned-book-recovery-implementation-audit.md#full-hybrid-run-on-the-target-scan)
and used PyMuPDF 1.28.2, OpenCV 5.1.0, and Tesseract 5.5.0 with English trained data
SHA-256 `7d4322bd2a7749724879683fc3912cb542f19906c83bcc1a52132556427170b2`.
All stages ran on the CPU.

```sh
make book-ocr BOOK_PDF="$scan" BOOK_CONFIG=samples/hybrid-pdf/recovery.yaml \
  BOOK_REUSE_FROM="$baseline" BOOK_PAGES="$range" BOOK_OUT_DIR="$shard_root"
make book-ocr BOOK_PDF="$scan" BOOK_CONFIG=samples/hybrid-pdf/recovery.yaml \
  BOOK_REUSE_FROM="$assembled_cache"
make book-ocr-review-queue BOOK_RUN="$run"
make book-ocr-structure BOOK_RUN="$run"
make book-ocr-render BOOK_RUN="$run" BOOK_PAGE_FALLBACK=1
```

The first command ran in six concurrent ranges of up to 178 pages, with the profile's
25-page batches. It reused all 1,067 renders, ran `hybrid` on every page with zero OCR errors,
and reran `blocks` and `resolve` on 1,032 pages each. The other 35 outputs of each downstream
stage matched by cache key. The second command assembled one whole-book run from the shards
and reused all 4,268 committed page stages.

| Check | Result |
| --- | --- |
| Synthetic scan | The regression failed on version 4 at the single-drawing assertion. Version 5 publishes only the drawing. Index text, its folio, isolated leaders, a short line, and clipped bleed have matching vault and queue crops. |
| Mixed and native controls | The mixed fixture keeps all five planted visuals, including the scanned and rotated controls. Native-image reuse and ambiguous caption tests pass. |
| Full scan proposals | 9,770 on 1,057 pages before, 2,295 on 845 pages after, a 76.5% reduction. The source-frame boxes of all 7,475 removed candidates are now `unknown` proposals. The 113,964 proposals carrying OCR text match the baseline exactly. |
| Dense index pages | PDF pages 1007, 1017, and 1027 went from 34, 29, and 31 figure proposals to zero. They have 60, 55, and 69 unreadable regions respectively, including ink below the old figure size threshold. |
| Review queue | 73,946 entries and crops across 1,067 pages. The queue contains 9,637 unreadable entries, including 2,162 regions beyond the removed candidates. The other entries are 64,273 low-confidence and 36 formula-table. |
| Removed proposals | All 7,475 match an unreadable ledger block at the exact original coordinates. Each block has a queue entry and a vault marker referencing the same crop, and the crop exists in both locations. |
| Figure assets | The vault inventory went from 3,805 published figure assets to 1,612. The labelled graph on PDF page 350 retained its caption association and the same 878 x 516 crop, with SHA-256 `8b93ead4c34e07e6328e35aa929eaa682260d8394bcf962e712898caa4510c15` in both runs. |
| Vault validation | Passed with zero findings and four warnings covering 112 references in mapping gaps, 1,845 ambiguous references, 697 structure conflicts, and 862 fallback folio mappings. |
| Repository gates | `make ci` passed all 533 tests and the format, lint, typing, complexity, shell, documentation, planning, and schema checks. `make lint-md` passed. |

Curved tables can still produce figure candidates. PDF page 633 retained 11 proposals,
including joined rules and text. This comparison measures figure routing on the target
scan. An unaccounted removed box, a missing crop or marker, or a change in the labelled
graph crop would overturn the acceptance comparison. The release profile's OCR accuracy
still depends on the pilot reference.

## Handoff

The forward plan went from 18 tasks to 17, with the agent lane moving from 12 to 11 and
six human-assisted tasks remaining. The updated visual routing serves
`scanned-book-recovery`. The [release gates](../plan.md#human-assisted-tasks) still govern
qualification of that capability.
