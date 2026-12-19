# Opening folio on a header-numbered scan

## Work contract

Recover both aerospace scans for human review and investigate the missing printed 1
reported in [the previous audit](0084-multi-scan-recovery-multi-scan-target-run.md).

## Implementation and decisions

Check the centered opening footer against the following header sequence.

## Acceptance evidence

The synthetic opener previously returned a fitted gap. It now returns an observed folio.
A 2 followed by 4 does not qualify. All nine folio tests passed.

On 2026-12-18 and 2026-12-19, both raster scans identified by digest in the previous audit
ran through quick-start and resume with MinerU 4.2.3 standard, vLLM 0.30.0, FlashAttention 2
and native CUDA sampling. Layout used the RTX 4060 Ti 16 GB. The CPU structure pass found
printed 1 as observed on PDF 14 of the 1,043-page scan and PDF 18 of the 1,067-page scan.
Both runs completed every page. Their vaults validated with zero findings and five and six
warnings respectively. The longer scan still lacks the chapter beginning on printed 527.
A competing header, unread footer or missing following number can prevent the repair.
This is a check of page numbering and coverage, not proof of transcription accuracy.

### Merged coverage and audit

On 2026-12-19, `make compare-scan` found the same text with anchor Jaccard 0.9102 and
six shared text-key tokens. The longer scan held 56 repeats. Of the 1,050 edition slots,
1,004 were shared, seven were unique to the longer scan and 39 to the shorter scan.
`make merge-scan` selected 722 longer and 328 shorter pages. Its CPU recovery reused
all 1,050 CUDA layout results and recomputed none. All selected source rasters matched
the corresponding merged pages at default PyMuPDF resolution. Every layout record
named the winning run. The Arabic sequence covered 1 through 1033 in order, including
527 through 564 from the shorter scan. This does not establish that front matter
without printed labels is complete.

Vault validation returned no findings and three warnings. It left 1,748 ambiguous
references unlinked, reported 109 structure conflicts and used fallback mappings on
190 pages. The automated review queue was empty. A visual check of the eight pages
from `make approve-scan` with seed 184 found three matches and five discrepancies.
PDF 7 misplaced a contents heading, 568 omitted a table caption, 667 missed a caption
and included facing-page text, 685 introduced a duplicate and a false identifier, and
694 fused footnote markers to numbers and omitted notes. These are reasons for human
review. The targeted sample cannot estimate the book-wide error rate.

## Handoff

Direct request. No forward plan changes.
