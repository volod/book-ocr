# document-citation-assisted

## Work contract

```markdown
#### document-citation-assisted

When a scan's text cannot settle a field, the operator has no recorded way to ask an agent or
to declare the value.

- Serves: `document-citation` -- [Document citation](../design/spec.md#document-citation)
- Agent status: CLEAR
- Dependencies: The identity record and the local fields are
  [document citation](current/book-recovery/citation.md).
- User-visible outcome: `book-ocr identify --assist` writes a prompt for Claude Code or another
  model that reads images. `--proposal FILE` folds its answer in. `make identify-scan RESULT`
  walks the operator through every field and records the decisions.
- Scope boundary: The `book-ocr.identity-proposal` contract, the candidate-page set and its
  digest, the prompt, proposal checks, the interactive session, `identity/declared.json`, and
  the Make target. Nothing is sent by the product.
- Data and artifact paths: `<run>/identity/prompt.md`, `<run>/identity/pages/`,
  `<run>/identity/agent-proposal.json`, `<run>/identity/declared.json`.
- Execution path: `src/book_ocr/recovery/identity/assist/`, reusing the approval session's
  asker protocol, `make/multiscan.mk`, and tests with scripted answers.
- Acceptance gates: A proposal for another candidate set, a bad checksum, or a page outside the
  set is refused. A value confirmed by recovered text enters as `agent`. A value read only from
  the image enters only after the operator accepts it. An operator declaration survives
  recomputation after a review decision changes the title page.
- Documentation target: [Scanned book recovery](current/book-recovery.md).
```

## Implementation and decisions

`src/book_ocr/recovery/identity/assist/` holds the assisted method: `candidates.py` (the
candidate-page set, its digest, and `identity/pages/`), `prompt.py` (`identity/prompt.md`),
`judge.py` (the proposal checks), `fold.py` (`--assist` and `--proposal`), `report.py` (the
proposal's values in the record's rejected list), `session.py` and `show.py` (the interactive
session). The `book-ocr.identity-proposal` contract is new
(`src/book_ocr/contracts/identity_proposal.py`, registered, schema regenerated).
`book-ocr identify` gains `--assist` and `--proposal`; `book-ocr scan-identify` and
`make identify-scan` (`make/multiscan.mk`) run the session. The session answers through the
approval session's `Ask` and `Say`; the terminal asker moved from `scan_approve.py` to
`cli/recovery/asking.py` so both sessions use one.

Decisions:

- The candidate pages are the pages the local method reads (`fields/pages.py` now exposes
  them as `candidate_pages`), including a page with no recovered text: a title page the
  recognizer missed is the case an image-reading agent helps most. The digest covers the
  source digest and each page's number, rendered-image digest, and recovered text, so a review
  decision on a candidate page makes the proposal stale; the spec's "stale proposal" is this.
- A digest mismatch refuses the whole file. A page outside the set, a failed ISBN checksum, or
  an implausible year refuses that value only, and the refusal is recorded with its reason, as
  the local model's refusals are.
- `--assist` copies the candidate images into `identity/pages/` beside their text, rather than
  naming the render-stage paths as the approval prompt does, so the operator can hand one
  folder to a model outside this project.
- Folding writes `agent` values into `identity/declared.json`, so a value the operator folded
  in survives a later recomputation like any other decision. It fills only a field that holds
  nothing and that the operator has not decided. A confirmed value that differs from the
  field's value is listed among the rejected candidates for the operator to choose, since
  overriding a rule value with an agent's silently would hide the disagreement. The spec now
  says so.
- An ISBN is confirmed when the cited page prints the same ISBN in any form, so an agent that
  writes the 13-digit form of a hyphenated or ISBN-10 print is not mistaken for an image-only
  reading.
- `book-ocr identify --adopt` used to overwrite `identity/declared.json` whole, which would
  have erased the session's decisions. Adoption now replaces only earlier adopted values; an
  operator or agent value and a cleared field stay. `tests/recovery/identity/fields/test_declared.py`
  is the regression case, and the spec's adoption paragraph says so.
- The make target follows the multi-scan pattern: `make identify-scan` runs
  `book-ocr scan-identify`, as `make approve-scan` runs `book-ocr scan-approve`.
- Creators are compared as names with roles, so an agent's editors differ from the same names
  read as authors.
- The prompt names absolute paths, so it can be followed from any directory or handed out.
- The front-matter run on a development scan found two rule defects in the local method:
  a contributor biography holding ` / ` was parsed as a catalog record (`isbd.py` now refuses a
  block without areas whose title part holds a sentence break), and a preface sentence about an
  earlier edition was read as an edition statement (`dates.py` now requires the statement on a
  line of at most 16 words). `tests/recovery/identity/fields/test_rules.py` has a regression
  case for each, on invented text; both fail on the old rules.

## Acceptance evidence

Accepted on 2026-12-11.

- A proposal for another candidate set, a bad checksum, or a page outside the set is refused:
  `tests/recovery/identity/assist/test_fold.py::test_a_proposal_for_another_candidate_set_is_refused_whole`
  refuses the whole file and writes no declarations;
  `test_text_confirmed_values_enter_as_agent_and_image_values_wait` refuses a misread ISBN
  (`checksum fails`) and a year citing body page 20 (`not one of the candidate pages`) and
  records both among the rejected candidates; `tests/cli/test_scan_identify.py` exits 2 on a
  stale proposal.
- A value confirmed by recovered text enters as `agent`: in the same test the authors, which
  the copyright page's text holds, enter with `agent` provenance and page evidence, and the
  citation becomes `Example, A., & Sample, B. (2019). Lunar Relay Station Design (2nd ed.).
  Orbit House Press. ISBN 9781234567897.`, with the earlier citation kept as an alias; an ISBN
  written in 13 digits is confirmed by the hyphenated print; a field the operator cleared is not
  refilled.
- A value read only from the image enters only after the operator accepts it:
  `test_session.py::test_an_image_value_enters_only_when_the_operator_accepts_it` keeps the
  subtitle out when the operator answers `keep` and records it as `agent-image`, with the
  operator's name in its note, only on `accept`.
- An operator declaration survives recomputation after a review decision changes the title
  page: `test_an_operator_declaration_survives_a_review_decision_on_the_title_page` declares a
  publisher without a page, writes a reviewer edit on the title page's publisher line, resumes
  the run, and the recomputed identity (new text digest) keeps the operator's publisher and the
  citation, while the old proposal is now refused as stale.
- The session also re-asks a correction until its ISBN checksum holds and a page lies in the
  scan, and waits (exit 1) when the operator asks for a second opinion first;
  `tests/recovery/identity/fields/test_declared.py` pins declaring, clearing, and adoption that
  keeps the operator's values.
- Real run: on 2026-12-11, PDF pages 1-24 of a development scan of the target handbook,
  recovered with the shipped MinerU standard CUDA profile on the NVIDIA RTX PRO 3000 Blackwell
  Laptop GPU (layout stage on the GPU, 144 page stages in about four minutes), identified with
  the rules only. Claude Opus 5.5 followed `identity/prompt.md`, read the title and copyright
  page images, and wrote the proposal; `--proposal` folded it in, and `make identify-scan` with
  the operator accepting the editors gave `Wertz, J. R., et al. (Eds.). (2011). Space Mission
  Engineering: The New SMAD. Microcosm Press. ISBN 9781881883159.` A rerun repeated the record
  byte for byte. The run, the two rule defects it found, and what would overturn it are in
  [document citation](../current/book-recovery/citation.md#measured-on-a-development-scan). No
  page image or recovered text is committed.
- `tests/recovery/identity/` and `tests/cli/test_identify.py`, `tests/cli/test_scan_identify.py`:
  all passed. `make ci` on the final tree: passed, 955 tests, 0 findings in each check.

## Handoff

The citation in published artifacts (`document-citation-artifacts`) and the multi-scan
integration (`document-citation-multiscan`) remain open. `multi-scan-target-run` no longer
requires this task; its identification step can now use `make identify-scan`. Finding for that
run: the title-page rule still takes affiliation lines as creator names and misses an editors
label on the target handbook, which the assisted method corrected here; the full run decides
whether the rule needs a fix.

Plan counts: before, 4 tasks (agent lane 4: CLEAR 3, RUN NEEDED 1); after, 3 tasks (agent lane
3: CLEAR 2, RUN NEEDED 1). Capability affected: `document-citation`, still `planned` in the
registry while its two other tasks are open.
