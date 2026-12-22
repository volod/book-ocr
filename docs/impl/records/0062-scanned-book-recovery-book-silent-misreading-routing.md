# 0062 -- book-silent-misreading-routing

## Work contract

```markdown
#### book-silent-misreading-routing (optional)

MinerU reports no confidence, so a word it misreads reaches the vault and the corpus with no
marker. On the 25 pilot pages the improved reading still printed `velocity` for `vehicle`,
`altitude` for `attitude`, and wrong digits in index locators -- about two silent misreadings
per thousand words ([record 0049](records/0049-pdf-source-ontology-stage-1-implementation-audit.md)).
The full CUDA run printed the equation numbers (25-2) and (25-3) on PDF 795 as `\tag{[5]}` and
`\tag{25}`, with no marker ([record 0058](https://github.com/volod/book-ocr/blob/v2.0.0/docs/impl/records/0058-scanned-book-recovery-book-vault-obsidian-acceptance.md)).
A second local reader can disagree there, but merged per block it is useless as it stands:
RapidOCR lines under MinerU's regions opened 2,261 unresolved spans on the 25 pilot pages,
flagging 34% of all words to catch 20 of 69 aligned word errors (0.4% precision).

- Serves: `scanned-book-recovery` -- [Scanned book recovery](../design/spec.md#scanned-book-recovery)
- Agent status: BLOCKED BY HUMAN
- Research: yes
- Dependencies: Agent support: a profile that merges MinerU regions with a second line reader
  per block, the disagreement spans the resolver already opens, their crops, and the evaluation
  on the accepted pilot reference. Owner support that gates the adjudication arm: run candidate
  adjudicator models the agent cannot install here -- a local VLM region reader such as
  GLM-OCR or Qwen3-VL under Ollama, and, on the development scan only, frontier models as
  adjudication truth for the disagreement crops -- and hand back their verdicts per crop.
- User-visible outcome: either the queue shows MinerU's likely misreadings with useful precision,
  or a closed-research section says why it cannot yet and what would reopen it.
- Scope boundary: in scope -- per-block disagreement from a second local reader, an optional
  local adjudicator that only routes a span to review and never edits text, measurement on the
  pilot and a seeded whole-book sample. Out of scope -- any stage that sends a page out after
  release, model-written text, and changing the release profile's readings.
- Data and artifact paths: runs and crops under `$DATA_DIR/book-ocr/`; counts in the task record.
- Execution path: `make book-ocr` with the merged profile over the pilot, `book-ocr score`, and
  the queue over a seeded whole-book sample; the owner's adjudicator verdicts joined by crop id.
- Acceptance gates: on the pilot, recall of MinerU's word errors and the share of flags that are
  real errors, per page class, with the queue size per page projected to the whole book. Adopt a
  router only if at least one flag in ten is a real error and it catches at least half of the
  errors; otherwise close negative in [future research](future-research.md) with the measured
  numbers as the reopening bar.
- Documentation target: [Uncertainty and review](current/book-recovery/uncertainty-and-review.md).
```

## Implementation and decisions

The owner delegated the adjudication arm to the agent: Claude Opus 5.5 read the crops itself and
stood in for the frontier adjudicator on the development scan. A local VLM adjudicator was then
installed at the owner's request and scored against the bar this measurement sets (below).
No production code changed and no profile changed. The harness is evaluation scripting kept
beside its run evidence, outside the repository, as for [record 0049](0049-pdf-source-ontology-stage-1-implementation-audit.md).

**A cleaner second reader.** The first measurement in record 0049 merged RapidOCR's page lines
under MinerU's regions. On the turned pages it read the page the wrong way up, and lines that
cross a region boundary were cut mid-word. Here every MinerU block with text is cut from a 300 dpi
render of the source page, padded by 8 pixels, and turned upright by the page's measured
orientation from the `signals` stage (pages 131, 132, and 135 are turned 180 degrees). Two local
readers then read each crop: RapidOCR 3.10.0 (PP-OCRv6 small, ONNX Runtime, CPU, with word boxes)
and Tesseract 5.5.0 (`--psm 6`, English, with word boxes and confidences). The 600 dpi render
adds no detail; the scan itself is the resolution limit.

**Words and alignment.** A word is a whitespace token after NFKC, dash and quote folding, edge
punctuation stripping, letter-hyphen-letter joining, and line-end dehyphenation. Table HTML tags
and inline `$...$` math are blanked, so offsets stay in the primary reading. A formula block
contributes only its equation number. MinerU's words in each block are aligned, with
`difflib.SequenceMatcher`, against each reader's words from the same crop. A MinerU word is
**confirmed** by a reader that has it in an equal run. It is **disputed** when a near-miss
substitution sits against it (character similarity at least 0.5, or two numbers paired one to
one). It is **unread** when the reader has no counterpart.

**Truth.** The same alignment against the accepted pilot reference, with reference blocks taken
from inside the MinerU region in upright reading order, proposed 33 errors and left 188 words
unaligned. The agent checked every proposed error and every unaligned number against the scan.
Eleven are real MinerU misreadings. The rest are alignment artifacts (index lines paired across
rows, a running header joined to a body hyphen) or **defects of the accepted reference**: on
PDF 132's turned table, the reference prints 10 words the scan does not (`Identity` for
`Identify` twice, `RSIing`, `Frouther`, `fall`, `corelated`, `varabies`, `measurmements`,
`sourcest`, `rssd`), and MinerU reads all 10 correctly. The eleven:

| PDF page | Class | MinerU | Printed | Notes |
| ---: | --- | --- | --- | --- |
| 131 | small footnotes | `altitude` | attitude | glyphs read as `altitude` at scan resolution; context only |
| 131 | small footnotes | `Papoulin` | Papoulis | curved right edge |
| 351 | grey background | `velocity` | vehicle | |
| 638 | grey background | `425` | 625 | folio |
| 977 | dense formulas | `C-23` | C-25 | equation number |
| 1006 | severe curvature | `Alded` | Aided | |
| 1007 | multi-column | `291-291` | 291-293 | index locator |
| 1017 | multi-column | `201` | 263 | index locator |
| 1017 | multi-column | `953` | 955 | index locator |
| 1017 | multi-column | `611` | 631 | index locator |
| 1017 | multi-column | `418` | 438 | index locator |

That is 11 silent misreadings in 14,214 MinerU words, 0.8 per thousand. Record 0049's "about two
per thousand" counted alignment noise and the reference defects. Seven of the eleven are numbers.

**Routers.** Each rule is evaluated on every MinerU word. A flag is correct only when it lands on
one of the eleven. The resolve spans of record 0049's line merge are scored with the same truth.

| Router | Flags | Per page | Caught | Recall | Precision |
| --- | ---: | ---: | ---: | ---: | ---: |
| Resolve spans, RapidOCR line merge (record 0049) | 3,703 | 148.1 | 8 | 0.727 | 0.0022 |
| RapidOCR disputes | 368 | 14.7 | 1 | 0.091 | 0.0027 |
| Tesseract disputes | 940 | 37.6 | 2 | 0.182 | 0.0021 |
| Either disputes | 1,192 | 47.7 | 3 | 0.273 | 0.0025 |
| Both dispute | 116 | 4.6 | 0 | 0 | 0 |
| Either disputes with a dictionary word | 289 | 11.6 | 0 | 0 | 0 |
| A number either disputes | 328 | 13.1 | 2 | 0.182 | 0.0061 |
| **A number neither reader confirms** | **381** | **15.2** | **7** | **0.636** | **0.0184** |
| Any word neither reader confirms | 1,360 | 54.4 | 9 | 0.818 | 0.0066 |
| Any word either reader fails to confirm | 4,656 | 186.2 | 11 | 1.000 | 0.0024 |

The second readers fail where MinerU fails. Both read `altitude`. RapidOCR reads `Alded` too.
Neither reads the curved gutter of the index pages, where five of the errors are. A real
disagreement is therefore rare at an error and common elsewhere, in table cells, exponents, and
index leaders. The best local rule is the bolded one. It catches 7 of 11 and passes the recall
gate, but only 1 flag in 54 is real, against the gate's 1 in 10.

Per page class, for the bolded rule:

| Class | Pages | Words | Errors | Caught | Flags | Per page |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Dense formulas | 3 | 1,092 | 1 | 1 | 8 | 2.7 |
| Grey background | 2 | 1,177 | 2 | 1 | 32 | 16.0 |
| Gutter corner | 2 | 1,285 | 0 | 0 | 13 | 6.5 |
| Labelled diagrams | 3 | 1,706 | 0 | 0 | 12 | 4.0 |
| Landscape | 2 | 1,488 | 0 | 0 | 6 | 3.0 |
| Large tables | 3 | 1,531 | 0 | 0 | 199 | 66.3 |
| Multi-column | 2 | 1,063 | 5 | 5 | 100 | 50.0 |
| Normal | 2 | 757 | 0 | 0 | 1 | 0.5 |
| Severe curvature | 3 | 1,790 | 1 | 0 | 4 | 1.3 |
| Small footnotes | 3 | 2,325 | 2 | 0 | 6 | 2.0 |

Only dense formulas reach one in ten (1 of 8), on a single error. Multi-column, which here is the
index, holds five errors and 100 flags.

**Whole-book sample.** Twenty pages drawn with seed 0 from the 1,042 non-pilot pages with
MinerU text (PDF 86, 160, 203, 211, 295, 296, 310, 461, 528, 545, 592, 636, 651, 749, 806, 848,
880, 999, 1021, 1059), read from the 1,067-page release-candidate run of record 0049 with the same
two readers. The bolded rule raised 232 flags, 11.6 per page, about 12,400 for the book. The
agent adjudicated a seeded sample of 48 against the crops. MinerU was right on all 48; three
index locators on PDF 1021 sit at the limit of the scan's resolution. Precision on the book is 0
of 48, with a one-sided 95% upper bound of 6.1%. Six flags on PDF 999 were exponents written as
inline LaTeX, which the word harness blanks. MinerU had them right, and a production router would
compare them as math, so the projected queue is slightly high.

**What a local adjudicator would have to do.** An adjudicator only removes flags, so a router's
recall is at most that of the flags it judges. Over the bolded rule's 381 pilot flags, an
adjudicator that only routes must keep at least 6 of the 7 real errors and at most 54 of the 374
false flags. That is a false-alarm rate no higher than 14% at 86% recall on errors. Over the
3,703 merged spans it would need 6 of 8 at a false-alarm rate of 1.5%. Reading crops itself, the
agent met the first bar on the book sample (no false alarm in 48). But a frontier model cannot
ship: after release no page leaves the host. The local candidate scored next falls far short.

**Local VLM adjudicator (Qwen3-VL 8B).** On the owner's follow-up request, the strongest
vision model this host holds was installed in isolation and scored against that bar. Ollama
0.40.21 ran from its release tarball under `$DATA_DIR/venvs/`, bound to 127.0.0.1, with its
model store under `$DATA_DIR/models/`, and found the GPU through CUDA (compute 12.0).
`qwen3-vl:8b-instruct` (6.2 GB at 4-bit) ran fully on the GPU (about 7 GB of 8 GB). The default
`qwen3-vl:8b` tag is the reasoning variant: it ignores `think: false` and answered empty.
GLM-OCR (0.9B) was also pulled. It transcribes whatever crop it is given and ignores the
question, so it cannot adjudicate in this protocol.

The model never saw MinerU's word. It was hidden as `⟦?⟧` in MinerU's passage, and the model
copied what the scan prints there. Its view was the reader line holding the words before the
hidden one, with 1.5 line heights of margin, upscaled to at least 240 pixels high. A formula
showed the whole block, with the question about its equation number. Temperature was 0. The
protocol was fixed on a smoke test over the 7 real errors, which could only favour recall, and
then run once over every flag: 1.06 s per flag on the GPU. The first pass was stopped by host
memory pressure, because the runner mapped the weights into 9.3 GB of RAM. It resumed from its
journal with `use_mmap` off (1.6 GB), which changes no output.

| Keep the flag when the model | Real kept (of 7) | False kept (of 374) | Recall | Precision | Book sample: kept of 232 (of the 48 checked, all false) |
| --- | ---: | ---: | ---: | ---: | --- |
| Reads something other than MinerU | 3 | 147 | 0.273 | 0.020 | 96 (17), about 5,100 for the book |
| Reads something else or cannot read it | 6 | 186 | 0.545 | 0.031 | 124 (26), about 6,600 for the book |

Neither policy meets the bar (at most 54 false flags kept). Of the three real errors the first
policy keeps, two were kept because the model lost its place: it replied with words, or read
the number from another index line. One was a reading: `436` where the scan prints 438. Of its
147 false keeps, 85 are a different number, 55 are words (the model lost its place), and 7
differ only in punctuation. Better localisation alone would still leave 85 false keeps.

**Decision.** Close negative. No local router meets both gates, with or without the local
adjudicator. The release profile's readings, the queue, and the vault are unchanged.

## Acceptance evidence

Status: **accepted** on 2026-12-05, closed negative.

**What ran.** On 2026-12-05 the ASUS V16 V3607VH (Intel Core 5 210H, 14 GiB RAM) read the 25
pilot pages and the 20 sample pages. The second readers used the CPU only: RapidOCR on ONNX
Runtime and Tesseract need no GPU, and the GeForce RTX 5050 Laptop GPU (8,151 MiB) was idle
during them; only the Qwen3-VL adjudicator used it. Wall time was 16 min 13 s
for the pilot (rendering at 300 dpi and both readers) and 10 min 55 s for the sample. MinerU's
readings were reused from the release-candidate runs of record 0049, the pilot from the merged
run and the sample from the full run. The truth is the accepted reference of
[record 0050](https://github.com/volod/book-ocr/blob/v2.0.0/docs/impl/records/0050-scanned-book-recovery-book-pilot-reference-transcription.md),
corrected by the
agent's scan check of every disagreement and every unaligned number.

| Gate | Result |
| --- | --- |
| Pilot recall and precision per page class | Tables above. Best local rule: recall 0.636, precision 0.018 |
| Queue size projected to the book | 15.2 flags per page on the pilot (16,261 for 1,067 pages); 11.6 per page on the seeded sample (about 12,400) |
| Adopt only if at least 1 flag in 10 is real and at least half the errors are caught | Not met by any local rule; closed negative in the [closed-research register](../future-research.md#book-silent-misreading-routing----routing-mineru-silent-misreadings-to-review) |
| Adjudicator verdicts per crop | Agent verdicts on all 33 proposed pilot errors, every unaligned pilot number, and 48 of 232 sample flags, kept beside the run evidence |
| Local VLM adjudicator against the bar | Qwen3-VL 8B instruct: 3 of 7 real and 147 of 374 false kept, or 6 of 7 and 186 of 374 when an unreadable token is kept; bar not met |
| Release profile unchanged | No code, profile, or schema changed |

**What would overturn it.** The truth rests on one agent's reading of a low-resolution scan.
Four of the eleven errors, and three of the sample verdicts, sit at the limit of what the scan
shows. A different reading of those cannot lift the bolded rule from 1 in 54 to 1 in 10. A local
reader that does not share MinerU's blind spots could, as could a MinerU build that reports
per-token confidence.

## Handoff

The accepted pilot reference is wrong on 10 words of PDF 132's table, where MinerU is right. This
does not move a selection: MinerU's lowest winning lower bound in record 0049 is 0.107. It is
recorded here, and correcting the reference is the owner's call. No task is opened.

Plan counts: agent lane 0 before and after; human lane 4 before, 3 after
(`book-ontology-vault-review`, `stage-1-finalization`, `book-ocr-release`). This task was the
last forward task serving `scanned-book-recovery`. That capability stays `planned` until the final
release binds its reviewer verdicts. So `stage-1-finalization`, whose step 6 marks it shipped and
whose first acceptance gate is a `scanned-book-recovery` task, now serves it from that group
instead of `pdf-source-ontology`. Its steps, prerequisites, and gates are unchanged. No
capability status changes. `scanned-book-recovery` keeps its silent-misreading limitation, now
measured.
