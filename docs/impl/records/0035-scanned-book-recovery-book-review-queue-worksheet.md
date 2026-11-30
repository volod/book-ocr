# Book review queue worksheet

## Work contract

```markdown
#### book-review-queue-worksheet

A release reviewer decides queue entries -- accept the raw reading, accept the candidate, enter the
text, or mark it illegible -- against the crop and the scanned page. The library writes those
decisions (`apply_review_decision`) but ships no screen to make them on, so standalone release
review depends on a consumer's workbench.

- Serves: `scanned-book-recovery` -- [Reusable library and release gates](../design/spec.md#reusable-library-and-release-gates)
- Agent status: CLEAR
- Dependencies: Agent support: A local worksheet driven from tests through its HTTP endpoints. The
  queue and decision contracts in [uncertainty and
  review](current/book-recovery/uncertainty-and-review.md); the pilot worksheet in
  `src/book_ocr/pilot_review/` is the pattern to reuse.
- User-visible outcome: `book-ocr review-queue open <run-dir>` serves a local worksheet that shows
  each pending entry with its crop, its raw and candidate readings, and a link to its scanned page,
  writes each decision through `apply_review_decision`, and reopens at the first pending entry.
- Scope boundary: in scope -- the worksheet, its command and Make target, resuming at the first
  pending entry, a sampled-subset mode for the release sample, and byte-for-byte agreement with
  the decision writer. Out of scope -- editing the ledger, bulk acceptance, and any network
  exposure beyond localhost.
- Data and artifact paths: `src/book_ocr/review/`, `src/book_ocr/cli/review_queue.py`,
  `make/recovery.mk`, and `review/decisions.json` inside a run.
- Execution path: a planted run's queue driven through the worksheet endpoints in tests.
- Acceptance gates: `make ci` green; a decision made in the worksheet writes the same queue and
  decision bytes as `apply_review_decision`; reopening lands on the first pending entry; a stale
  queue is refused.
- Documentation target: `docs/impl/current/book-recovery/uncertainty-and-review.md` and the usage
  guide `docs/guide/usage.md`.
```

## Implementation and decisions

`book-ocr review-queue open` and `make book-ocr-review-queue-open` serve the worksheet
on loopback. The legacy `book-ocr review-queue <run-dir>` and the explicit `build`
subcommand both build the queue. The worksheet packages its own browser assets and shares
loopback request and response handling with the pilot worksheet.

The queue is checked against a read-only derivation from the run before serving it. Resolved
anchors must agree with the current ledger. Changes to the inputs or review records invalidate
an active session. Saves call `apply_review_decision` for the selected queue entry.

Sample mode takes a text file of distinct entry IDs and preserves queue order. Selection can
therefore happen once and be reused when reopening. Rows without an anchor are visible with
their source evidence. They need a ledger block before the existing writer can record a verdict.

## Acceptance evidence

Accepted on 2026-11-29. `make ci` passed all 520 tests and the formatting, lint, typing,
complexity, shell lint, documentation, spec-plan, and 19 schema-family checks.
`make lint-md` and `git diff --check` passed. `make build` produced a wheel containing the
HTML, CSS, and JavaScript for the queue worksheet.

The synthetic HTTP tests exercise all four actions and compare both persisted files byte for
byte with direct calls to `apply_review_decision`. They check reopening at the first pending
entry, subset isolation, invalid writes, a stale queue at startup, and conflict responses
after another session saves or the ledger changes.

### Supplied scanned handbook

On 2026-11-29, the Intel Core 5 210H host ran
`make book-ocr-review-queue-open BOOK_RUN="$run" BOOK_QUEUE_PORT=0` twice, with the full
queue and with `BOOK_QUEUE_SAMPLE="$sample"`. The inputs came from the 25-page CPU hybrid
pilot run documented in [0034](0034-scanned-book-recovery-book-hybrid-pdf-recovery.md).
The 1,067-page aerospace engineering scan had SHA-256
`89101813d4c695e9f992d540e751c4e2f4b80c6550f24d5d23e1a795383cb7c8`.
This check used the saved Tesseract 5.5.0 readings and PyMuPDF 1.28.2.

The full worksheet opened with 1,492 pending entries and started on PDF page 4. The
three-entry subset contained PDF pages 53, 426, and 979. The endpoint served the exact stored
PNG for each entry. The linked single-page PDF rendered to the same pixels as the corresponding
page of the source scan for all three pages. A request outside the sample returned 404.
Chrome 158 rendered the first crop and navigated to PDF page 426 at 1360 by 820 and
480 by 840. The queue and decision state were unchanged after the read-only check.

The sampled entries were low-confidence cases from the pilot. This check establishes access to
the queued evidence. Source accuracy and human verdicts on the selected release profile remain
separate release gates.

## Handoff

`make plan-status` moved from 8 to 7 tasks, with the agent lane down from 4 to 3 and
the human lane still at 4. The worksheet prerequisite was cleared from
`book-review-queue-resolution`, which remains human-gated and still requires
`book-pilot-reference-transcription`. The scanned-book recovery capability remains planned
until the full release gates pass.
