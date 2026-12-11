# document-citation-content

## Work contract

```markdown
#### document-citation-content

A recovered result has no identity beyond its source digest, so two scans of one edition look
unrelated and a fragment cannot be traced to its book.

- Serves: `document-citation` -- [Document citation](../design/spec.md#document-citation)
- Agent status: CLEAR
- Dependencies: none.
- User-visible outcome: `book-ocr identify RESULT` writes the identity record with the text key,
  the scan checksum, and the unidentified citation, and `book-ocr identify-match` prints each
  pair's relation from them.
- Scope boundary: The `book-ocr.document-identity` and `book-ocr.content-anchors` contracts,
  text selection, normalization, shingles, anchors, the text key, anchor passages, the
  unidentified citation, and the content relations (`same-scan`, `same-text`, `part-of`,
  `contains`, `unrelated`, `uncertain`). Bibliographic fields, the assisted method, and
  publication are out of scope.
- Data and artifact paths: `<run>/metadata/document_identity.json`,
  `<run>/metadata/content_anchors.json`; pure-text fixtures under `src/book_ocr/testing/`.
- Execution path: a new `src/book_ocr/recovery/identity/` package, contracts in
  `src/book_ocr/contracts/identity.py`, CLI commands under `src/book_ocr/cli/recovery/`, and
  tests under `tests/recovery/identity/`.
- Acceptance gates: Seeded pure-text trials in Latin, Cyrillic, and Han text reach the
  specification's 95% token bar for same-edition and extra-section pairs, and unrelated pairs
  never share two tokens. A repeated page leaves the record unchanged, and a fragment's anchors
  lie within its book's anchors. Every content relation in the pair matrix is the planted one.
  The record repeats byte for byte. If the bar is missed after tuning the initial parameters,
  record the negative result as the specification states and ship citations without text
  keys.
- Documentation target: [Scanned book recovery](current/book-recovery.md).
```

## Implementation and decisions

`src/book_ocr/recovery/identity/` computes a result's identity after its structure is built:
`pages.py` selects the reliable text (content blocks, marked spans cut out, repeated pages left
out), `words.py` normalizes and splits it in any script, `textkey.py` derives shingles,
anchors, and the text key, `relation.py` decides how two results relate, and `record.py`
writes the records atomically, skipping a write whose bytes are unchanged. The
`book-ocr.document-identity` and `book-ocr.content-anchors` contracts are new
(`src/book_ocr/contracts/identity.py`) with their schemas. `book-ocr identify` and
`book-ocr identify-match` are the commands (`src/book_ocr/cli/recovery/identify.py`).
`src/book_ocr/testing/identity_text.py` generates seeded book text in Latin, Cyrillic, and Han
script and scans of it that lack, repeat, or misread pages.

Decisions:

- The specification first gave the text key four tokens. Seeded trials missed the 95% bar for
  Han with four (55 of 60 same-edition pairs), and four-word shingles let 13 of 60 unrelated
  Han pairs share a token, so the key has six tokens of five-word shingles. The measurement
  table is in [document citation](../current/book-recovery/citation.md#text-key). The
  specification was amended in the same change.
- The twice-seen word filter would let a repeated page create anchors, because every word on it
  is seen twice. Pages that the scan-defect detector reads as repeats are left out before
  counting, so a repeating scan has the anchors of the plain one.
- A scanned chapter that holds a third of its book reaches an anchor Jaccard of about 0.33, above
  the `same-text` threshold. `part-of` and `contains` are now decided before `same-text` and
  need the overlap to be one-sided: at least half of one result in the other and less than half
  of the other in it. The specification's relation list was amended in the same change.

## Acceptance evidence

Accepted on 2026-12-11.

- `tests/recovery/identity/test_textkey.py` (6 passed): 20 seeded trials per script in Latin,
  Cyrillic, and Han. Scans that lack 3% of pages and misread 3% of words, against scans that
  lack 2% and misread 1.5%, share at least two tokens in at least 19 of 20 trials. So do a scan
  and the same text with an extra section. No unrelated pair shares two. A fragment's anchors are
  a subset of its book's, more text never removes an anchor, and a text under 32 anchors has no
  key.
- `tests/recovery/identity/test_relation.py` (8 passed): `same-scan`, `same-text`, `part-of`,
  `contains`, `unrelated`, and `uncertain` are each decided as planted.
- `tests/recovery/identity/test_identify.py` (19 passed, shared with
  `document-citation-bibliographic`): a scan repeating two pages has the plain scan's anchors and
  citation, a rerun leaves the identity record byte for byte, and a 15-page chapter is
  `part-of` its book.
- `tests/cli/test_identify.py` (3 passed): both commands, their output, and exit code 2 on a
  missing result or a single result.
- `make ci`: passed (see `document-citation-bibliographic` for the final tree).

## Handoff

The text-key numbers come from generated text. The first real measurement is the target-scan
run (`multi-scan-target-run`), which records both scans' text keys and their relation.
