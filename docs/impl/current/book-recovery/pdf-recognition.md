# Local PDF Recognition Evaluation

Run `book-ocr survey pdf-evaluate` (or `make book-pdf-evaluate`) with a source PDF, frozen pilot,
and standalone profile. The runner checks the PDF checksum, pilot size, and page IDs before
copying the selected pages. It retains the original PDF objects and geometry. The pilot reading
coordinates use the same native-resolution pixel frame as the recovery pipeline.
[Operator setup and commands](../../../guide/usage.md#local-pdf-recognition-evaluation)

| Lane ID | Input and configuration |
| --- | --- |
| `baseline` | Paired controls and one pilot subset. Normal Docling PDF baseline, with its original OCR fallback order and image-only PDF check. |
| `docling-tesseract` | Paired controls and each pilot page. Explicit full-page Tesseract CLI with English language data. |
| `docling-rapidocr` | Paired controls and each pilot page. Explicit full-page RapidOCR with the English PP-OCRv6 medium models on ONNX Runtime. |
| `docling-region` | Paired controls. PDF-aware layout-region mode with RapidOCR and the same table pipeline. |
| `unstructured-hi_res` | Paired controls and each pilot page. YOLOX layout, English Tesseract and Table Transformer structure recognition. |
| `unstructured-ocr_only` | Paired controls and each pilot page. English Tesseract using Unstructured's OCR-only dispatch. |
| `markitdown` | Paired controls. Built-in PDF text extraction with plugins disabled. |
| `standalone` | Frozen pilot through the supplied `book-ocr run` profile and its stage manifest. |

The paired controls preserve the same visible two-column text and ruled 3-by-3 table. The mixed
version keeps the left column as PDF text and embeds the right column and table as raster images.
Checks count exact occurrences of four planted lines, compare their relative reading order, and
require 0.35 intersection-over-union with a planted line box for a source match. The table check
compares cell values and spans and measures the reported region against the original grid. The
prose qualification flag requires full, mapped raster-control coverage in column order and
nonempty, mapped text on every pilot page. Table qualification can be assessed separately.

The evaluation report records requested lanes, effective options, empty or failed pages,
fallbacks, elapsed time, and sampled peak process-tree RSS when telemetry is installed. Raw
Docling documents pass through the existing structured block adapter. Unstructured coordinates
scale from their declared pixel frame and its table HTML supplies the grid. MarkItDown text
carries no source boxes. The baseline Markdown and citation sidecar remain available to the
existing scoring workflow.

`book-ocr survey pdf-score` checks the accepted transcription and per-page digests against the
frozen pilot, then uses the existing quality metrics on the saved readings. It reports paired
per-class margins and page-bootstrap intervals where both lanes emit the metric. Release profile
selection remains part of the [human-verified pilot comparison](tool-selection.md#pilot-comparison).
Use `--controls-from` for baseline and standalone controls completed in a separate evaluation
of the same frozen pilot.

## Evidence

On 2026-11-28, on an Intel Core 5 210H host in CPU mode, the four OCR candidates ran on the
25 frozen image-only pages of the aerospace engineering handbook and on the paired controls.
No candidate cleared the general page-reading gate. The explicit Tesseract lane and both
Unstructured modes returned 24 nonempty pilot readings. All three missed the title page at PDF
page 4. Docling with RapidOCR returned 25 nonempty readings and recovered the exact synthetic
table in all three encodings. It put one of six raster-control prose pairs out of order.
Keep its saved readings for table scoring against the independent reference.

On the mixed control, Unstructured `hi_res` kept both native prose lines and the exact raster
table, and dropped both raster prose lines. `ocr_only` recovered and mapped all four lines in
column order and emitted no table grid. Docling's region probe kept both native and both raster
lines plus the exact table. It grounded three of four lines and reversed one pair. MarkItDown
returned the two native lines on the mixed control, all four lines on the native control, and
an empty image-only reading. It reproduced the native table as an exact Markdown grid without
source boxes.

On 2026-11-29 the checked-in MinerU standard profile completed all six recovery stages on the
25 frozen pages using the RTX 5050 Laptop GPU on the same host. Peak device-wide VRAM rise was
2,896 MiB, within the profile's 3,000 MiB budget on this run. The existing Docling baseline
used Tesseract on the image-only subset and returned nonempty readings on 24 of 25 pages. OCR
was disabled on its mixed control, which yielded only the native column.

See the per-lane runtimes, fallback counts, control results, and reopening conditions in
[task record 0033](../../records/0033-scanned-book-recovery-book-local-pdf-recognition-evaluation.md).
