# Local PDF Recognition Evaluation

## Work contract

```markdown
#### book-local-pdf-recognition-evaluation

The standalone pipeline needs comparable evidence on whether an explicit Docling RapidOCR
configuration or an Unstructured layout lane can improve scan recovery. MarkItDown's PDF
extra provides a text-layer control.

- Serves: `scanned-book-recovery` -- [Local PDF recognition evaluation](../design/spec.md#local-pdf-recognition-evaluation)
- Agent status: RUN NEEDED
- Research: yes
- Dependencies: The local handbook scan under `$DATA_DIR/books/` must match the checksum in
  `samples/aerospace-engineering/pilot_pages.json`. Use pinned local engine environments,
  including Poppler and Tesseract with English language data for Unstructured.
- User-visible outcome: a reproducible shortlist of local configurations with evidence of what
  each recovers, where it fails, and which outputs can enter the pilot comparison.
- Scope boundary: compare `docling[rapidocr]>=2.0` with explicit RapidOCR and Tesseract,
  `unstructured[pdf]>=0.18` with `hi_res` and `ocr_only`, and `markitdown[pdf]>=0.1` on paired
  synthetic PDF controls. Probe PDF-aware region OCR if the resolved Docling version offers it.
  Keep PDF processing local. Profile adoption belongs to the human-verified pilot comparison.
- Data and artifact paths: `src/book_ocr/survey/`, `src/book_ocr/compare/`, synthetic fixtures in
  `src/book_ocr/testing/`, and candidate outputs and environment freezes under `$DATA_DIR`.
- Execution path: check source checksum and pilot page IDs. Exercise native, raster, and mixed
  versions of synthetic pages. Run the eligible OCR lanes on the same frozen pilot
  pages alongside the existing Docling baseline and standalone profile. Reuse the survey and
  comparison runners where possible. Follow the
  [heavy-run evidence guide](../guide/heavy-runs-and-evidence.md).
- Acceptance gates: `make ci` is green. Record the actual backend, strategy, language, versions,
  render settings, wall time, peak memory, and per-page failures and fallbacks. Use synthetic
  ground truth to check recovery, coverage, column order, table structure, and source-region
  mapping before shortlisting. Verify which native and raster regions each converter returns on
  mixed pages, including the MarkItDown control. Preserve each shortlisted lane's output and
  parameters for scoring against the verified reference.
  A lane that cannot recover or ground the required content has a valid negative result when
  the record includes a reproducible failure and a reopening condition.
- Documentation target: [Tool selection](current/book-recovery/tool-selection.md).
```

## Acceptance evidence

### Run contract

On 2026-11-28 the converter comparison used an Intel Core 5 210H host with 14 GiB RAM in CPU
mode. The 1,067-page aerospace engineering handbook is image-only. The source SHA-256 is
`89101813d4c695e9f992d540e751c4e2f4b80c6550f24d5d23e1a795383cb7c8`.
The 25 original PDF page numbers and class assignments are frozen in the
[pilot selection](../../../samples/aerospace-engineering/pilot_pages.json). The source checksum
and page IDs matched it. All 25 scoring frames use the original 150 dpi rendering.

The paired control keeps the same four prose lines and 3-by-3 table across an embedded-text PDF,
a full-page 200 dpi raster PDF, and a mixed PDF with native left-column text and raster
right-column text and table. Region coverage requires at least 0.35 intersection-over-union.
Table cells and spans are compared in row-major order. Relative prose order measures the
agreement across the six pairs of planted lines when all four lines are present.

The operator commands are under
[local PDF recognition evaluation](../../guide/usage.md#local-pdf-recognition-evaluation).
The campaign requested all eight lane IDs with the checked-in
[provisional profile](../../../samples/aerospace-engineering/provisional-mineru-standard.yaml).
On the first day the host had no CUDA device, and the exact profile refused its 3,000 MiB VRAM
requirement. A CPU diagnostic with that requirement set to zero committed 17 of 25 layout
stages before the interruption. On 2026-11-29 the controls were restarted with
`BOOK_PDF_LANES=standalone,baseline,markitdown` on the same host with the RTX 5050 Laptop GPU
(8,151 MiB, NVIDIA driver 595.99.02) available. The scorer verified identical source digest,
frozen selection bytes, and all 25 pixel frames across the two evaluations.

| Runtime | Pinned settings |
| --- | --- |
| Docling | 2.150.1, Docling Core 2.107.1 and Docling Parse 7.26.0. Heron layout and TableFormer Accurate with cell matching. OCR scale 3 at 216 dpi. |
| RapidOCR in Docling | RapidOCR 3.10.0, ONNX Runtime 1.32.0, English PP-OCRv6 medium. Full-page and PDF-aware region modes. |
| Tesseract | CLI 5.5.0 and Leptonica 1.86.0. English `eng.traineddata` SHA-256 `7d4322bd2a7749724879683fc3912cb542f19906c83bcc1a52132556427170b2`. |
| Unstructured | 0.27.6, inference 1.6.17, pytesseract 0.3.15, Poppler 26.01.0 and English Tesseract. Both modes rasterize at 200 dpi. |
| MarkItDown | 0.1.5, built-in PDF converter with plugins disabled. |
| Standalone MinerU | 4.2.3, standard tier, MinerU2.5-Pro-2605-1.2B Q8_0 with llama.cpp and WebGPU ONNX on the RTX 5050. |

Each lane retains its environment freeze, input settings, output pages, and worker log. The
report also fingerprints the local Docling model files. Unstructured YOLOX weights came from
revision `7680d6f857780bcf8d49916aa2e8881bd49dee3e` of `unstructuredio/yolo_x_layout`.
Its Table Transformer came from revision `f4d4bdc85c3fe4b1fa49658882a5d38bbdd0f343`.

### Converter results

Each synthetic cell gives **exact prose lines recovered / mapped**, followed by **correct
order pairs**. Order denominators count pairs with both lines present. All three Docling
configurations returned the exact grid on all three input encodings. Unstructured `hi_res`
also returned the exact grid in all three. Their raster-table IoUs were 0.9819 and 0.9599,
respectively. OCR-only emits no grid. MarkItDown reconstructs the native table's Markdown
grid exactly, with no bounding box. It emits no grid for the raster or mixed input.

| Lane | Native | Raster | Mixed | Nonempty pilot pages | Wall seconds | Peak RSS MiB |
| --- | --- | --- | --- | --- | ---: | ---: |
| Docling Tesseract | 4 / 0, 5/6 | 4 / 4, 6/6 | 4 / 0, 5/6 | 24/25 | 363.43 | 2,521.4 |
| Docling RapidOCR | 4 / 4, 5/6 | 4 / 4, 5/6 | 4 / 4, 5/6 | 25/25 | 3,583.98 | 2,930.4 |
| Docling PDF-aware regions | 4 / 0, 5/6 | 4 / 4, 5/6 | 4 / 3, 5/6 | Control only | 88.07 | 2,143.1 |
| Unstructured `hi_res` | 4 / 4, 5/6 | 4 / 4, 5/6 | 2 / 2, 1/1 | 24/25 | 158.16 | 1,809.7 |
| Unstructured `ocr_only` | 4 / 4, 6/6 | 4 / 4, 6/6 | 4 / 4, 6/6 | 24/25 | 138.50 | 754.6 |
| MarkItDown | 4 / 0, 5/6 | 0 / 0, absent | 2 / 0, 1/1 | Control only | 0.37 | 97.3 |

Timings include process startup and model loading. The RapidOCR batch shared CPU resources with
the interrupted CPU profile diagnostic, so its timing is descriptive. MarkItDown used the
successful isolated-script rerun after the first launch inherited an import from the project.
On the mixed page, its two readings came from the native left column and it returned no raster
prose or cells.

The mixed `hi_res` reading likewise came from the native left column, but it recovered the
raster table. The PDF-aware region probe returned each native and raster line once and matched
both native lines and the first raster line to source. No Unstructured page switched away from
its requested strategy. The three 24/25 OCR candidates were empty on PDF page 4. Visual review
confirmed that page has a title, credit text, and publisher text. The explicit Docling Tesseract
lane output a figure region there. Its log records orientation-detection fallbacks on PDF pages
4, 18, 102, 131, 135, 154, 258, 316, 350, and 979, with OCR continuing without the OSD rotation.
Both full-page Docling candidates hit three TableFormer decode-limit fallbacks, each retaining
the table text in a single cell.

### Existing Docling baseline

The baseline selected Tesseract on the frozen image-only subset and the raster control.
It disabled OCR on the native and mixed controls. It recovered four prose lines on the native
and raster controls, with 5/6 and 6/6 relative pairs ordered, respectively. It recovered the two
native lines on the mixed control and no raster lines or table cells. The native and raster
Markdown each contain all nine cell values. The shared table parser treats Docling's compact
one-dash separator as an extra row, giving a grid similarity of 0.8667. The citation sidecar
provides page offsets. Region mapping is unavailable for that lane.

The baseline supplied 24 nonempty page readings, with only the image placeholder on PDF page 4.
The whole lane, including controls and startup, took 377.94 seconds with peak process-tree RSS of
3,390.5 MiB. Ten orientation warnings use Docling's internal batch ordinals. No backend switch
occurred. The table decoder used single-cell fallback twice on PDF page 1007 and once on PDF
page 1017.

### Eligibility and reopening

The whole-page shortlist is empty. Each newly evaluated full-page lane missed a required
prose-pair, geometry, or pilot coverage check. Keep the RapidOCR output as a table-scoring
candidate because it supplied all 25 readings and an exact grid on each synthetic form. Three
decode-limit fallbacks make human-verified large-table scoring necessary before any routing
decision. The region probe supplies a mixed-page recovery fixture for `book-hybrid-pdf-recovery`.

- Docling Tesseract reopens with source-grounded text on page 4 and the same correct raster order.
- Docling RapidOCR reopens for general reading with all six raster pairs in order and 25 grounded
  pilot readings. Its mixed-region mode needs all four planted source matches and correct order.
- Unstructured `hi_res` reopens with both raster lines recovered on the mixed page, all six
  raster pairs ordered, and source-grounded title-page text.
- Unstructured `ocr_only` reopens for full-page prose scoring with a grounded title-page reading.
  Its table capability would require the exact grounded control grid.
- MarkItDown would become an OCR candidate if the built-in local PDF converter recovered the
  raster lines without substituting a remote vision path.

### Standalone control

The checked-in profile completed render, signals, classes, layout, blocks, and resolve on all
25 frozen pages with no failed or blocked stage. It took 343.09 seconds and held 1,481.7 MiB
peak process-tree RSS. NVML observed 2,874 MiB attributed to the process tree and a 2,896 MiB
device-wide rise over idle. That clears the 3,000 MiB declared budget for this run.
The ONNX engine selected the discrete WebGPU adapter and llama.cpp selected the GPU.
These are coverage and runtime readings. The accepted reference is the gate for accuracy.

### Gates

Accepted on 2026-11-29. `make ci` passed all 501 tests and the format, lint, typing, complexity,
shell, documentation, spec-plan, and contract checks. `make lint-md` and `git diff --check`
passed.

The checksum, frozen page IDs, paired controls, both real controls, and local candidate outputs
were verified. The final index derives table fidelity and baseline fallback scope from the saved
raw output. Both evaluation directories load together for scoring, yielding 25 RapidOCR and
standalone submissions and 24 for each other OCR lane and the baseline. The human acceptance
gate applies to the independent reference and the release score.

## Implementation and decisions

The survey command preserves converter outputs before normalizing structured source boxes and
table grids. A second command scores saved readings after verifying the accepted reference hash,
source hash, pilot identity, and per-page acceptances. The synthetic gate qualifies OCR lanes for
general page reading. Table recovery can also be examined on its own. Release comparison and
profile adoption require the independent transcription.

## Handoff

The plan moves from 10 to 9 tasks, from 6 to 5 in the agent lane and with 4 human-assisted tasks.
The evaluation unblocks `book-hybrid-pdf-recovery` and `book-pilot-reference-transcription`.
The [closed-research register](../future-research.md#book-local-pdf-recognition-evaluation----a-general-purpose-local-pdf-lane)
tracks the general-lane result and reopening conditions.
