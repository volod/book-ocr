# Multi-scan recovery on the development handbook

## Work contract

```markdown
#### multi-scan-target-run

The two development scans of the target handbook have not been identified, compared, merged,
or approved.

- Serves: `multi-scan-recovery` -- [Multi-scan recovery](../design/spec.md#multi-scan-recovery)
- Agent status: RUN NEEDED
- Dependencies: Two full quick-start runs on the GPU host, one per development scan, under
  `$DATA_DIR/book-ocr/`; the commands are
  [multi-scan recovery](current/book-recovery/multi-scan.md). Use the published
  [citation views](current/book-recovery/citation.md#published-citation).
- User-visible outcome: A recorded comparison of the two scans, a merged result, and an approval
  record for the result the operator keeps.
- Scope boundary: Running the shipped commands on the two development scans and recording the
  evidence. No change to selection rules unless the evidence shows a wrong choice.
- Data and artifact paths: `$DATA_DIR/book-ocr/quick-start-*/` and the merge output directory.
- Execution path: `make quick-start` per scan, `make compare-scan`, `make merge-scan`,
  `make identify-scan` on the merged result when a field stays open, `make approve-scan`.
- Acceptance gates: The record names the GPU, the stages that used it, and the local model used
  for identification. It gives each scan's citation with its identification level, and the
  pair's relation with the shared tokens and anchor Jaccard. It also gives the reuse count of
  the merge, the recommendation with its statistics, the merged result's full citation, and the
  approval verdict with its reviewers. A wrong relation or a missing field that a page of either
  scan shows is a finding to fix before acceptance.
- Documentation target: [Scanned book recovery](current/book-recovery.md).
```

## Implementation and decisions

The first source is the 1,067-page colour and grayscale raster scan
(`89101813d4c695e9f992d540e751c4e2f4b80c6550f24d5d23e1a795383cb7c8`). The second is the
1,043-page raster scan (`7589d34c46ae0f231843df569b3ac3f3a765a1464dd3eaa2787495de1fe72bd3`).
The first contains a cover, title leaf (PDF 4), and copyright leaf (PDF 5). The second begins
with the matching title leaf (PDF 1) and goes directly to the contents. Both title leaves
credit the same three editors and name the publisher. The first scan's copyright leaf lists
the two binding ISBNs, the 2011 copyright, and a 2015 printing. A printing is separate from
an edition statement.

A CPU replay of the rules on a prior full MinerU Standard 4.2.3 recovery of the first scan
selected cover PDF 1 and returned six creator entries, including affiliations and mixed roles.
The rule now takes a matching title leaf with a publisher when the larger heading's page has no
imprint. It carries a standalone editor credit across the following blocks and skips
recognizable institution and series lines. A second read of the same recovery on 2026-12-12
selected PDF 4 and returned exactly the three printed editors. The publisher and primary ISBN
agreed with PDF 5.

The diagnostic also exposed untyped OCR title lines, a stray contents locator, a wrapped
affiliation treated as a catalog record, and a preface reference treated as an edition statement.
The fixes preserve the front matter past the contents, read the title above an explicit editor
credit on a leaf with an imprint, and reject the incomplete responsibility and edition
statements.

The comparison had matched the shorter scan's title leaf to the longer scan's cover (word-bigram
Jaccard 0.5094), although the longer scan's title leaf scored 0.8049. It placed both copies of
contents page vii after the body at a spurious Arabic 19. Matching the strongest pairs first
preserved the cover and aligned the two title leaves. Numbering now discards Arabic candidates
where Roman folios bracket the contents. Planted regressions reproduced both failures.

## Acceptance evidence

Accepted on 2026-12-12. The development host has an NVIDIA GeForce RTX 5050 Laptop GPU with
8,151 MiB. The first quick-start stopped during environment setup and was restarted using
its cached wheels.

`make ci` passed 1,007 tests, the static checks, and the drift check for all 37 contract families.
The earlier static run flagged title-page candidate selection complexity. Extracting the
per-page candidate made the complete gate pass.

### CUDA quick-start

Quick-start installed MinerU 4.2.3, vLLM 0.30.0, and the MinerU2.5-Pro-2605-1.2B weights.
`layout` used CUDA for the vLLM model and the Torch small models. `render`, `signals`,
`classes`, `blocks`, and `resolve` ran on the CPU. During the shorter scan,
`nvidia-smi` on driver 595.112.07 measured 4,896 MiB for the vLLM engine and 654 MiB for
the page reader together.
The stock preflight accepted all 1,067 pages. Its layout server could not find `nvcc`;
pointing `CUDA_HOME` at the environment's compiler then exposed an incompatible compiler
and header combination (13.5 and 13.0). Those attempts were stopped and the same run
directory was resumed to keep the committed CPU stages.

An isolated `make book-ocr` probe of PDF 4 set `VLLM_USE_FLASHINFER_SAMPLER=0` to use vLLM's
native GPU sampler. The model and FlashAttention stayed on CUDA; the probe finished all
six stages. Layout took 277.047 seconds including 225.4 seconds of server startup and
warmup. The full recovery was resumed with that configuration.

The system journal on 2026-12-12 recorded a suspend at 11:53:42 EET during PDF page 338
and a wake at 12:55:32 EET. The shared vLLM server continued reporting one running request
and zero token throughput. The page retry reached that same server and stalled. At that
point the run had committed 337 layout results and 325 resolve results. A separate probe
on a fresh CUDA server finished all six stages for page 338 after a 45.2-second server
startup. A synthetic subprocess timeout reproduced the server reuse bug. Bounded page
retries now close a timed-out server and start a fresh one before the next attempt. The
two full runs were queued in sequence under a sleep inhibitor for the duration of the run.

The 1,067-page run finished recovery at 16:28:17 EET with all 6,402 page stages done and
zero failed or blocked. The last resume kept 2,187 committed stages and ran the remaining
4,215. The median layout time over the 1,067 successful page reads was 9.509 seconds. The
document structure maps none of printed 527-564, corroborating the gap seen in the earlier
source checks.
The local rules produced the same `isbn` citation as the front-matter diagnostic, using
8,851 anchors from 655,006 words. The published vault returned zero validation findings and
six warnings. The local-only knowledge package verified all 3,340 members and covered all
1,067 PDF pages (SHA-256 `7fc333e06e448a1fbbae505a8cb852b8201c23e0984a0142c502c9eaa2e1645a`).
The second `make quick-start` accepted all 1,043 pages of the shorter scan and started
recovery with the same CUDA profile at 16:36:09 EET. The resumed run finished at 19:42:29
EET with all 6,258 page stages done and zero failed or blocked. It kept 817 committed
stages and ran 5,441. The median layout time over the latest 1,043 successful page reads
was 8.305 seconds. The shorter vault returned zero validation findings and five warnings.
Its local-only package verified all 3,264 members and covered all 1,043 PDF pages
(SHA-256 `69aee07d6969e5ddef54427d6895a68115c1295bacf0d23e21057ad273675646`).

### Full-book comparison

`make compare-scan` read `same-text`, with five shared text-key tokens and anchor Jaccard
0.9100. The inputs' citations were:

| Input and level | Citation |
| --- | --- |
| 1,067-page scan, `isbn` | Wertz, J. R., et al. (Eds.). (2011). Space Mission Engineering: The New SMAD. Microcosm Press. ISBN 9781881883159. |
| 1,043-page scan, `title` | Wertz, J. R., et al. (Eds.). (n.d.). Space Mission Engineering: The New SMAD. Microcosm Press. [text key 1c8cefad 48c819a8 df6c596e ccff60af 7df75e1c e4c04e59]. |

The `book-ocr identify` replay with Qwen3.5 9B Q4_K_M on the full shorter reading left its
bibliography and level unchanged. The Ollama 0.40.21 runner used the GPU at 100% placement,
6,358 MiB, and an 8,192-token context (model digest prefix `56671c2ab938`). The published
rules-based citation remains grounded in the title leaf, which has no publication year or
ISBN. The 2011 copyright and both ISBNs are visible on the longer scan's copyright leaf.

| Reading | Longer scan | Shorter scan |
| --- | ---: | ---: |
| Edition slots held | 1,011 | 1,043 |
| Repeated PDF pages | 56 | 0 |
| Unique content slots | 7 | 39 |
| Shared slots won | 467 | 292 |
| Shared slots tied | 245 | 245 |
| Content words | 802,386 | 782,516 |
| Uncertain spans | 0 | 1 |
| Recommended pages | 719 | 331 |

The union had 1,050 slots, 1,004 shared slots, zero folio conflicts, and every Arabic folio
in its reported range of 2-1033. The shared chapter opening immediately before printed 2
shows a centered folio 1. Layout read the digit and structure left the slot unnumbered.
The shorter scan supplied printed 527-564 and 1033. The longer
scan supplied printed 592-593 and 841, plus four unnumbered slots absent from the shorter
scan. Visual spot checks confirmed those gaps and the final index folio. The shorter
scan's uncertainty rate rounded to zero despite one open omission.

### Full-book merge and review

`make merge-scan` reproduced the independent comparison and recovered all 1,050 selected
pages. It finished the recovery pass at 20:00:30 EET, using 1,050 input layout stages and
recomputing zero recognition stages. It also reused 379 classes and 379 resolve stages.
The merge passed GPU preflight and used the committed CUDA readings while the remaining
work ran on the CPU. The merged PDF SHA-256 is
`1591ddcc5d90b271e6bf1a394c728cb60276c663626b781519743b0098f7ffd0`.

Every merged page's rendered pixel digest matched the selected source page. Each reused
layout record named the selected input and bound the merged page's signal digest. The merged
identity listed both input citations and source digests. Its `isbn` citation was
"Wertz, J. R., et al. (Eds.). (2011). Space Mission Engineering: The New SMAD. Microcosm Press.
ISBN 9781881883159."

`make identify-scan` kept the verified fields and left the edition open. The copyright leaf
states a printing, and the title leaves supply the title, subtitle, editors, and publisher.
The identified record was byte-identical after the session. The merged vault validated with
zero findings and three warnings. The local-only package verified all 3,316 members and
covered all 1,050 PDF pages (SHA-256
`f1f4f790fdb5d52020d8bd17621374e3adc5a59a1932209d06f719be367d565d`).

`make approve-scan` recorded `needs-work` with reviewer `Codex development audit` and
seed 184. Four of eight sampled pages matched and four showed errors. PDF 7 moved a
contents heading across columns, PDF 667 included a caption from the facing page,
PDF 685 repeated a fragment with a misread identifier, and PDF 694 lost footnotes and
fused superscripts into table values. The review queue was empty and the automatic checks
passed. The record binds the reviewed sample and eight artifact digests, including the
identity, merge plan, and package. `make approve-scan` with `SCAN_STATUS=1` reported the
verdict current and returned the documented nonapproval exit status.

### Front-matter diagnostic

On 2026-12-12, the shipped hybrid profile recovered PDF 1-28 of the 1,067-page scan and
PDF 1-24 of the 1,043-page scan on the CPU with Tesseract 5.5.0. `make compare-scan` read
`same-text` with one shared text-key token and anchor Jaccard 0.5752. The longer input
read at level `isbn` and the shorter at level `title`. The shorter scan omits the copyright
leaf, and its dated preface alone does not establish a copyright or publication year.

Outside the diagnostic slice, the earlier full recovery of the longer scan recorded a gap
at printed 527-564. Visual spot checks on the shorter PDF found printed 526 on PDF 539,
the next chapter opening on PDF 540, printed 564 on PDF 577, and the following chapter
opening on PDF 578. This is direct evidence that the scans can supply different content.
It does not measure how the full comparator aligns every page in that interval.

| Result | Citation |
| --- | --- |
| 1,067-page scan slice and merged diagnostic | Wertz, J. R., et al. (Eds.). (2011). Space Mission Engineering: The New SMAD. Microcosm Press. ISBN 9781881883159. |
| 1,043-page scan slice | Wertz, J. R., et al. (Eds.). (n.d.). Space Mission Engineering: The New SMAD. Microcosm Press. [text key 8003f076 d2ef6570 451ffc27 5485b8bb 00ec6c6b 2b5a80b7]. |

The longer slice had 57.80 uncertain spans per thousand content words and the shorter had
31.92. The final diagnostic comparison found 24 shared slots and four unnumbered pages held
only by the longer scan. The longer scan won two shared slots and the shorter won 22. The
recommendation was to merge six pages from the longer scan and 22 from the shorter. The false
contents folio had produced a phantom gap of 14-18 before the fix.

`make merge-scan` recovered and published the 28-page diagnostic. The rendered pixels of
every merged page matched the input page named by the merge plan. The hybrid stage reads the
source PDF and recomputed all 28 recognition stages. The ledger reused six resolve stages.
A reporting fix now counts hybrid recognition, and the resumed plan records 0 reused and 28
recomputed. The vault had zero validation findings and three warnings. The local-only
2.1.0 package verified with 104 members, and the merged identity names both inputs.

`book-ocr identify --model qwen3.5:9b-q4_K_M` on the shorter diagnostic slice used Ollama
0.40.21 and model digest prefix `56671c2ab938` with an 8,192-token context. Ollama reported
100% GPU placement and `nvidia-smi` showed 6,358 MiB for its runner. The citation remained at
level `title` with the year and ISBN open.
[Model information](https://ollama.com/library/qwen3.5:9b-q4_K_M)

`make approve-scan` recorded a current `needs-work` verdict with reviewer
`Codex development audit` and seed 184. Six sampled pages showed OCR errors or spurious
text and two were skipped. The review queue had 665 open entries. The approval bound the
published artifacts and merge provenance. These numbers cover the opening pages only.
Full scans can expose additional ordering conflicts, gaps, and recognition differences.

### Body-window diagnostic

On 2026-12-12, the same CPU Tesseract profile recovered 17 pages of the longer scan
(PDF 540-544 and 574-585) and 47 pages of the shorter (PDF 536-582). Visual checks on both
source PDFs confirmed six shared pages that the comparator had left separate. Their OCR
word-bigram Jaccard scores ranged from 0.3371 to 0.4586, below the standalone threshold
of 0.5. The shared pages sit beside stronger matches. The comparator now follows adjacent
pairs with at least 64 shared bigrams and Jaccard 0.30, stopping at physical PDF gaps or
conflicting read folios. An unnumbered slot now uses its nearest preceding numbered slot,
including a folio read only in another scan.

`make compare-scan` then found nine shared slots, up from three, and 51 total slots, down
from 57. It identified the four repeats in the longer window and kept printed 527-564 as
38 unique slots supplied by the shorter scan. PDF 582 in both scans shows printed 569.
The OCR left it unnumbered, and its slot now follows 568, where the image places it.
The recommendation was to use five pages from the longer window and 46 from the shorter.
Visual inspection of the six pairs and the synthetic PDF-gap and folio-conflict tests bound
the matching change. Complete scans can expose overlaps or breaks that the selected ranges
exclude.

The body window also exposed an edition statement taken from a bibliography because the
opened subset's end was treated as the back cover. Bibliographic candidates now use the
source PDF's edges. An isolated body window may still return a running-header title, so
its citation and relation are provisional.

### CUDA prefix diagnostic

On 2026-12-12, a comparison of committed CUDA readings from the longer scan's first 124
pages and the shorter scan's first 120 aligned all 120 shared pages. That exposed a citation
error in the shorter scan. Its physically upright title leaf had seven usable lines with a
positive median baseline vote of 6.453 square pixels, which fell below the old eight-line
minimum. The band fallback instead turned the page 180 degrees. The reversed recognition led
the citation rules to a repeated affiliation in the body.

A sparse-page regression reproduced that choice. The signal stage now preserves the facing
when at least four lines support it with a median positive difference of at least one square
pixel. Rechecking the 18 previously turned pages in the longer scan preserved all 18 turns.
The shorter scan was stopped and resumed with the new recipe. Its PDF 1 ran layout again and
now reads the correct title, three editors, and publisher. The rechecked `title` citation
leaves the unprinted year and ISBN open. The CPU stage cache keeps the unchanged renders, and
layout stages with unchanged signal outputs remain reusable on resume.
The prefix comparison read `same-text` with six shared tokens and anchor Jaccard 0.9826.

The visual check also examined printed 50 and 51, where the longer scan won by content-word
count. It had recovered text in boxed passages that the shorter scan treated as figures. An
empty uncertainty count alone did not show this difference in recovery coverage.

The dry-run merge selected 104 pages from the longer prefix and 20 from the shorter. A
CPU render and signal pass on the 124 selected pages preserved every selected image. The
original exact lookup matched only the 104 pages from the longer scan. The other 20 had
identical images and effective turns, but their signal file carried a different PDF page ID.
The updated lookup verified all 124 readings against the selected input. A synthetic moved
page test exercises the actual cache copy, verifies the new page's committed input digests,
and requires an engine call when the requested turn changes. The dry run measures cache
eligibility on this prefix. The full merge measures reuse after recovery.

The longer scan and the first 800 committed pages of the shorter shared four text-key
tokens at anchor Jaccard 0.6985. All 38 slots for printed 527-564 came from the shorter
scan's PDF 540-577. The comparison initially split four same-folio pages at 402-404 and
687. Visual checks of both inputs confirmed the same content. The stored HTML tables
carried different base64 image data, which had been counted as words. Comparing visible
table text raised their bigram Jaccard from 0.0481-0.1332 to 0.6444-1.0000. The replay
joined all four pairs, raising shared slots from 758 to 762 and reducing conflicts from
four to zero. This replay excludes the shorter scan's last 243 pages.

## Handoff

The forward plan went from three tasks to two. The agent lane went from two to one, and
the human lane has one task. `multi-scan-recovery` remains shipped, and this run exercised
its citation, comparison, merge, reuse, and approval interfaces. The retained development
result carries a `needs-work` verdict. The remaining implementation audit and release
finalization are listed in the [plan](../plan.md).
