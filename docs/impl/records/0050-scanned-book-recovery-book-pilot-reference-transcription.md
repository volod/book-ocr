# 0050 -- book-pilot-reference-transcription

## Work contract

```markdown
#### book-pilot-reference-transcription

The release-profile comparison needs an accepted independent reference. Codex checked every
block of the 25 pilot pages against the scan ([record 0041](records/0041-scanned-book-recovery-book-pilot-agent-block-check.md)).
A second model family then re-checked a seeded sample of 30 confirmed fields (30 agree) and
every word on which the reference and the improved MinerU reading disagree, and scored the local
lanes against the unaccepted draft ([record 0049](records/0049-pdf-source-ontology-stage-1-implementation-audit.md)).
Recording the page acceptances is the owner's.

- Serves: `scanned-book-recovery` -- [Scanned book recovery](../design/spec.md#scanned-book-recovery)
- Agent status: HUMAN-GATED
- Dependencies: The [validated review bundle](current/book-recovery/tool-selection.md#pilot-reference-review)
  with the blind pre-draft, the agent check, and the independent re-check. The owner records one
  acceptance per page: their own after reading the page in the worksheet's flow view, or the
  delegated reviewer's, by running the prepared `accept-pilot-reference.py` beside the record's
  run evidence under `$DATA_DIR/book-ocr/`, which accepts each page's latest agent check in that
  reviewer's name. Agent support after that: finalize, compare, select, and pin.
- User-visible outcome: a verified reference transcription of the frozen pilot, a scored and
  selected release profile, and a mechanically validated vault and corpus from the library using
  that profile.
- Scope boundary: Preserve the blind pre-draft, the agent check, and the review history. Count
  an existing page acceptance only if its scan and exact accepted transcription still match. Use
  the accepted reference for the frozen comparison and the optional-correction decision. Engines
  this 8 GB host has not installed or cannot hold (MinerU2.5-Pro, PaddleOCR-VL, the vLLM page
  readers) are listed as not compared. Republish if the selected profile differs from the
  provisional one. Keep recovered page content under `DATA_DIR`.
- Data and artifact paths: reference and run artifacts under `$DATA_DIR/book-ocr/`; checksum,
  reviewer record, library build, and selected profile beside
  `samples/<book-slug>/pilot_pages.json`.
- Execution path: `book-ocr pilot-review finalize`, then `book-ocr compare` with `accepts`
  naming the finalized `acceptance.json`, over MinerU Standard read `upright`, RapidOCR, the
  Tesseract hybrid route, and the Docling baseline lane. Stage the release corpus and vault
  through the library commands.
- Human step: record the 25 page acceptances, own or delegated.
- Acceptance gates: `make ci` green; every pilot page carries an acceptance that names its
  reviewer and binds to the source and reference bytes; the comparison verifies the accepted
  digest. Report the reviewer's edits to agent-confirmed fields per field and the seeded
  sample's agreement as the reference's error; a candidate margin smaller than that error is no
  evidence for a selection. Report per-class margins and intervals against the baseline PDF
  lane, dangerous substitutions, and agreement with the unedited draft. Name candidates that win
  no class and keep the current profile where the comparison supplies no evidence of a safe
  improvement. Enable correction only if overall error falls and dangerous substitutions do not
  rise. Record negative decisions with reopening conditions in
  [future research](future-research.md). Before downstream review, pin the release vault, corpus
  and report with full page coverage, source provenance, and evidence of reproducible publication
  after resume for the selected profile.
- Documentation target: `docs/impl/current/book-recovery/tool-selection.md`.
```

## Implementation and decisions

The agent work and its findings are in the Stage 1 audit,
[record 0049](0049-pdf-source-ontology-stage-1-implementation-audit.md): the independent re-check,
the disagreement review, the release-candidate run, and the comparison defects fixed on the way
(a pre-draft formula requirement, the hand-made accepts file, the lost `upright` option, the
resolved lane's table captions, and the scorer's speed).

## Acceptance evidence

Status: **accepted** on 2026-12-01.

| Gate | Result |
| --- | --- |
| Page acceptances | 25 of 25, each naming its reviewer (Claude Opus 5.5, delegated by the owner, who ran the acceptance script) and bound to the scan and page bytes; `samples/aerospace-engineering/pilot-acceptance.json` |
| Reviewer edits to agent-confirmed fields | None |
| Seeded sample of confirmed fields | 30 of 30 agree (seed 0; one-sided 95% upper bound 9.5%) |
| Digest | `book-ocr score --acceptance` verifies the committed record against the finalized reference; the comparison reads the record and checks the page digest |
| Comparison | MinerU Standard read upright wins all 10 classes, lower bounds 0.107 to 0.640 over the Docling baseline, dangerous margin a gain in 9 classes and inconclusive in `normal`; RapidOCR, MinerU2.5-Pro, and PaddleOCR-VL win none (the last two not installed on the host). Margins in record 0049 |
| Selected profile | `samples/aerospace-engineering/provisional-mineru-standard.yaml`: the selection, so nothing is republished |
| Correction | Not evaluated -- no local correction model on the host -- and stays off; the candidate models are `book-silent-misreading-routing`'s |
| Release vault and corpus pinned | All 1,067 pages; vault 4,454 files and corpus 4,756 files reproduced byte for byte by a second publication; a cache-only resume cached 6,402 of 6,402 stages with every stage record unchanged. App checklist digest `f381ef4a...` |
| `make ci` | Passed |

## Handoff

`book-review-queue-resolution` was next; record 0051 closes it. Counts are in record 0049.
