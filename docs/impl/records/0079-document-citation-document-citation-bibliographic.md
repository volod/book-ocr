# document-citation-bibliographic

## Work contract

```markdown
#### document-citation-bibliographic

A recovered result does not say which book it is, even when its front matter prints the title,
creators, edition, year, and ISBN.

- Serves: `document-citation` -- [Document citation](../design/spec.md#document-citation)
- Agent status: CLEAR
- Requires: `document-citation-content`
- Dependencies: The pinned ASCII transliteration dependency is added to `pyproject.toml` and
  `uv.lock` in this task.
- User-visible outcome: The citation carries the creators, year, title, edition, publisher, and
  ISBN that the scan's pages support, with page evidence for each field. The default local
  method uses rules and, when the profile names one, a local Ollama model.
- Scope boundary: ISBN, year, edition, structured-record, title-page, and running-header rules;
  the edition pattern table; the citation and extended-name forms; ASCII folder names; the
  local-model proposal with its text check and cache; adoption from a matching result; the
  bibliographic relations (`same-edition`, `conflict`, `other-edition`). No catalogue lookup
  and no image reading in this method.
- Data and artifact paths: `<run>/metadata/document_identity.json`,
  `<run>/metadata/identity/` for the model cache; synthetic page fixtures under
  `src/book_ocr/testing/`.
- Execution path: `src/book_ocr/recovery/identity/`, a planted model stand-in for tests, the
  `identify` and `identify-match` commands, and `tests/recovery/identity/`.
- Acceptance gates: Synthetic editions in three scripts get their planted citations, extended
  names, and folder names. A misread ISBN digit is rejected and recorded. A bibliography ISBN
  outside the front and back matter is never read. A model value its cited page lacks is
  refused, and a cached answer is reused without calling the model. Every bibliographic pair
  in the matrix gets its planted relation.
- Documentation target: [Scanned book recovery](current/book-recovery.md).
```

## Implementation and decisions

`src/book_ocr/recovery/identity/fields/` reads every bibliographic field with page evidence:
`pages.py` selects the front matter and the last four PDF pages; `isbn.py`, `dates.py`,
`isbd.py`, `titlepage.py`, `headers.py`, and `names.py` hold the rules; `rules.py` applies
their precedence; `model.py` and `ollama.py` are the optional local model with its text check
and cache; `declared.py` applies declared and adopted values last. `cite.py` builds the
citation, the extended name, and the ASCII folder name with `anyascii` 0.3.3, pinned exactly in
`pyproject.toml` and `uv.lock`. `adopt.py` and `book-ocr identify --adopt` copy the fields of a
result with matching text. The `book-ocr.identity-declarations` contract is new.
`src/book_ocr/testing/identity_book.py` plants Latin, Cyrillic, and Han editions with title,
copyright, contents, and body pages, scanned complete, without front matter, repeating,
extended, as a fragment, misread, with a misread ISBN, and as a second edition.

Decisions:

- A Cyrillic or Han running header reduced to an empty key in `structure/text.py` and was
  dropped, so no non-Latin title page could be confirmed. The key now keeps letters of any
  script; `tests/recovery/document/structure/test_text.py` is the regression case.
- `detect_language` returned `en` for any text with one Latin letter, so a Han book with a Latin
  heading was English, and one Cyrillic letter made an English book Ukrainian. The script with
  the most letters now decides, adding `zh`, `ja`, and `ko`;
  `tests/recovery/publication/projection/test_language.py` is the regression case.
- The specification's evaluation requires that a second edition with a fifth of its text
  changed never reads `same-text`, but its relation list put `same-text` (Jaccard 0.3) before
  `other-edition`. A differing printed year or edition now decides `other-edition` first; an
  ISBN difference alone over the same text, as with two bindings, stays `same-text`.
  `same-edition` without a shared ISBN needs the title, first creator, and year present on both,
  so a scan without front matter reads `same-text` as the specification says. Both relation
  rules were amended in the same change.
- Contents pages are no longer read for fields: the front matter already holds them, and the
  synthetic body pages showed that a misread contents run would pull body text, with its cited
  ISBNs, into the field pages.
- A heading directly under the title is the subtitle even when it is name-shaped. A copyright
  line listing years (`(c) 2015, 2019`) gives the latest. The publisher read from a copyright
  line is the sentence that names it, without the mark and years. A Han personal name is two to
  four characters without spaces, and each Han or Kana character is its own syllable in a folder
  name.
- The specification now says a citation without a title reads `Untitled book`, and an edition
  statement without a number is kept as printed, in parentheses.

## Acceptance evidence

Accepted on 2026-12-11.

- `tests/recovery/identity/test_identify.py` (19 passed): the Latin, Cyrillic, and Han editions
  get their planted citations and folder names (for example
  `lunar-relay-station-design-ed2-example-2019`), and a chapter's extended name joins its
  heading, the citation, and its printed and PDF pages. The misread ISBN is rejected with its
  page and leaves a `title`-level citation. An ISBN cited in a body-page note of a scan without
  front matter is never read. Against the complete scan, the repeating, extended, and
  misread-ISBN scans read `same-edition`, the scan without front matter `same-text` (then
  adopting the complete scan's citation with `adopted` provenance), the chapter `part-of`, the
  second edition `other-edition` though it shares most of its text, and the Cyrillic and Han
  books `unrelated`.
- `tests/recovery/identity/fields/test_rules.py` (29 passed): ISBN forms and checksums, the copyright
  year, edition statements in nine languages, a catalog title area and a Ukrainian-style
  description, and family names in both orders and three scripts.
- `tests/recovery/identity/test_cite.py` (8 passed): creators, editors, `et al.`, `(n.d.)`, the
  text key, the unidentified forms, names in their own script, ordinals, extended names, and
  folder names.
- `tests/recovery/identity/fields/test_model.py` (3 passed): a planted model fills a year and
  a lower-case creator name that the rules missed, with `local-model` provenance and page
  evidence; its publisher and second creator, which the cited page lacks, are refused and
  recorded; an answer is reused without a call for the same model digest and called again for
  another. `fields/test_ollama.py` (2 passed) checks the Ollama request (JSON format, thinking
  off, temperature 0, seed 1), the served-model digest, and each failure, with no server.
- `tests/recovery/identity/test_relation.py` (8 passed): `same-edition`, `conflict`, and
  `other-edition`, including another edition over the very same text.
- `make ci` on the final tree: passed, 0 findings in each check.

## Handoff

The assisted method, the citation in published artifacts, and the multi-scan integration are
the open `document-citation` tasks. The development scans have not been identified yet; the
target-scan run will. The language guess still reads all Cyrillic as `uk`; a Russian book
needs `--language ru` for its unidentified citation.
