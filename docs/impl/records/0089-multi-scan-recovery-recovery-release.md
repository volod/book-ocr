# Offline recovery release

## Work contract

Improve the two-scan result and deliver a model-free release command with a complete
navigation and review manual. Check the extracted release and failure paths.

## Implementation and decisions

Extend multi-scan recovery. Preserve the prior approved result.

## Acceptance evidence

On 2026-12-19, on the Linux RTX 4060 Ti 16 GB host with 128 GB RAM,
Codex GPT-6 inspected the geometry and volume conversion tables against the
scans. Two additional block edits recovered a case-sensitive angle symbol and a
negative exponent. The resumed MinerU standard CUDA run reused recognition, with
6,298 cached stages and two fresh resolution stages. No new GPU inference was needed.
The release step used CPU and disk only. It requires no model.

The prior approved run stayed intact. The new approval checked eight computed
conditions and 18 pages at seed 184 including all 14 pages with the 42 edits.
All passed. The same-agent sample leaves unsampled transcription accuracy unknown.
The vault still reported 1,745 ambiguous printed references, 109 structure conflicts
and 189 fallback page mappings.

The synthetic two-scan test checked the source copy, guide, checksums and refusal
to replace a prior ZIP when a required note is missing. A real PDF check found
one missing front-matter label when using inferred structure. A regression covers
using the merge map for all reading copies. The wheel contained both templates.
The full CI run passed 1,018 tests.

The real release contained 5,336 ZIP entries and 3,163,238,062 bytes. Clean
extraction verified every listed SHA-256, all guide file links and 2,110 image
references. Of the 1,050 selected pages, 722 came from the 1,067-page scan and
328 from the 1,043-page scan. Source pixels, rotation-adjusted output pixels,
provenance and printed labels matched on all applicable pages. The PDF had 629
outline entries and extractable text on all 1,050 pages. A headless Chrome test
checked navigation, labels, tables, alternate images, search, rotation and notes.
Obsidian desktop itself was not run. Recheck after changing source, render or archive.

## Handoff

Closed `recovery-release` under `multi-scan-recovery`. Agent tasks went from zero to one
and back to zero. Human tasks stayed at zero.
