# Document Citation

A recovered result is identified by a short citation of the book it holds, computed from the
recovered content rather than the file. The promise, the citation form, and the boundary are in
the [specification](../../../design/spec.md#document-citation). Operator steps are in the
[usage guide](../../../guide/usage.md#identify-a-book).

| Command | Writes |
| --- | --- |
| `book-ocr identify RESULT [--language TAG] [--model NAME] [--adopt OTHER]` | `<run>/metadata/document_identity.json`, `<run>/metadata/content_anchors.json`; with `--model`, `<run>/metadata/identity/model-<key>.json`; with `--adopt`, `<run>/identity/declared.json` |
| `book-ocr identify-match RESULT RESULT...` | nothing; prints one relation per pair |

A RESULT is a run directory, a quick-start work directory holding one run, or a merge output
directory, as for the multi-scan commands. Identification needs the structure, which
`book-ocr structure` writes. It is not a stage: it never enters a stage key and never changes
recovered text. A rerun over unchanged inputs leaves both records byte for byte as they were.

Shipped: the identity record, the text key, the local rules for every bibliographic field, the
optional local model, adoption, and the relations. Not shipped yet: the assisted method
(`--assist`, `--proposal`, `make identify-scan`), the citation in published artifacts (corpus
front matter, vault folder and properties, package manifest), and the multi-scan integration.
Those are the open `document-citation` tasks in the [plan](../../plan.md).

## Identity record

`src/book_ocr/recovery/identity/identify.py` loads the run as the vault does, then writes the
`book-ocr.document-identity` and `book-ocr.content-anchors` records
(`src/book_ocr/contracts/identity.py`). The identity record holds the citation, the vault
folder name, the first heading outside the contents pages, the level (`isbn`, `title`,
`content`, or `scan`), every bibliographic field with its provenance and page evidence, the
rejected candidates, the text key, the scan (digest, PDF pages, printed coverage, repeated
pages), earlier citations as `aliases`, and the digests of the structure, resolved text, model
answer, and declarations it was computed from. The contract refuses a level that its evidence
does not support.

## Text key

`textkey.py` reads the resolved text of body, heading, caption, and footnote blocks with every
marked span cut out (`pages.py`), and leaves out every page that the scan-defect detector reads
as a repeat of an earlier one. `words.py` normalizes with NFKC and case folding and splits Han,
Kana, Thai, Lao, Khmer, and Myanmar text into characters. Shingles are five words; a shingle is
kept when two of its words have four or more letters and each of its words occurs twice in the
text. Anchors are the kept shingles whose 64-bit BLAKE2b hash lies in the lowest 1/64 of the
range, and the six smallest give the text-key tokens. A result with fewer than 32 anchors has
no text key.

Measured on 2026-12-11, on the development host's CPU, with the seeded generator in
`src/book_ocr/testing/identity_text.py` (60-page books of 200 words per page, a 3000-word
vocabulary drawn with a Zipf-like frequency). The run compared a scan that lacks 3% of pages
and misreads 3% of words against one that lacks 2% and misreads 1.5%, over 60 trials per
script; the extended scan adds six pages.

| Tokens | Script | Same edition shares 2+ | With an extra section shares 2+ | Unrelated shares 1+ |
| --- | --- | --- | --- | --- |
| 4 | Latin / Cyrillic / Han | 57 / 59 / 55 of 60 | 58 / 57 / 58 of 60 | 0 / 0 / 1 |
| 6 | Latin / Cyrillic / Han | 60 / 60 / 59 of 60 | 59 / 60 / 60 of 60 | 0 / 0 / 1 |

Four tokens missed the specification's 95% bar for Han, and four-word shingles let 13 of 60
unrelated Han pairs share a token, so the key has six tokens of five-word shingles. At 5% word
misreading, six tokens still reach 57-59 of 60 for the same edition. No unrelated pair shared two
tokens in an earlier 100-trial run with four tokens, nor in the pinned test. The pinned test
`tests/recovery/identity/test_textkey.py` repeats 20 trials per script at the bar. The generator's
text is not a real book's; a real book's vocabulary and a real recognizer's errors could move these
numbers, and the target-scan run records the first real measurement.

## Bibliographic fields

`fields/pages.py` reads the front matter (every page before the first observed arabic page, at
most 40) and the last four PDF pages, so an ISBN that a bibliography cites inside the book is
never read. `fields/rules.py` combines:

- **ISBN** (`isbn.py`): labeled, barcode, and side-by-side forms, ISBN-10 converted, a failed
  checksum recorded as rejected; the primary is the first on the copyright page, else the
  smallest.
- **Year and edition** (`dates.py`): the latest copyright year on a page with a rights
  statement, and edition statements in English, Ukrainian, Russian, German, French, Spanish,
  Italian, Portuguese, and Polish.
- **Structured record** (`isbd.py`): a catalog title area with ` / ` and an ISBD-style
  description with a heading, edition area, and publication area.
- **Title page** (`titlepage.py`): the tallest heading of a sparse front page, the next heading
  as subtitle, name lines, an editors label, and a publisher line. Its title is kept only when
  another page, a running header, or the record confirms it; otherwise it is rejected.
- **Running header** (`headers.py`): header text spanning two or more chapters that is not a
  section title, used when no title page survives.

`fields/model.py` asks an optional local model once per model digest, prompt version, and page
text, caches the answer, and keeps a value only when its cited page holds it; the rest are
recorded as rejected. A model value fills only a field the rules left empty.
`fields/ollama.py` is the Ollama client (temperature 0, fixed seed, JSON output).
`fields/declared.py` applies `identity/declared.json` last, so a declared or adopted value
survives recomputation.

## Citation and folder

`cite.py` builds the citation form of the specification, with the text key when the citation
has neither an ISBN nor both a creator and a year, and the unidentified form otherwise. The
vault folder name is the ASCII title words cut at 60 characters, `ed<N>`, the first creator's
family name, and the year, as far as they are known. A result without any field gets the PDF
stem and the first eight hex digits of the source SHA-256 digest. Transliteration uses
`anyascii`, pinned exactly so a folder name does not move with a release; each Han or Kana
character becomes its own syllable.

## Relations

`relation.py` decides, in order: `same-scan`; a shared ISBN (`same-edition`, or `conflict`
over disjoint text); `part-of` or `contains` when at least half of one result's anchors lie in
the other and less than half of the other's lie in it; `other-edition` when the title and
first creator agree and the year or edition differ; `same-text` at anchor Jaccard 0.3 or more,
naming any field that differs; `same-edition` when the title, first creator, and year agree on
both; `same-text` on two shared tokens; `unrelated` below Jaccard 0.05 with no shared work; and
`uncertain`. `adopt.py` copies the other result's fields, with `adopted` provenance, only for
`same-edition`, `same-text`, `part-of`, and `same-scan`, and only from a result that has
bibliographic fields.

## Verification

`tests/recovery/identity/` pins the text key, field rules in several scripts, the citation and
folder forms, the relation matrix, the local model's refusal and cache, and end-to-end runs of
`src/book_ocr/testing/identity_book.py`. That fixture plants Latin, Cyrillic, and Han editions
with title, copyright, contents, and body pages. Their scans are complete, without front
matter and misreading 5% of words, repeating pages, extended, a chapter fragment, with a
misread ISBN, a second edition with a fifth of its text changed, and unrelated. Every scan gets
its planted citation and relation to the complete scan. `tests/cli/test_identify.py` covers the
commands.

Two structure fixes came with this work. A running header in Cyrillic or Han script used to
reduce to an empty key and be dropped (`structure/text.py`). The language guess now takes the
script with the most letters, where any Latin letter used to make a Han text English
(`publication/projection/language.py`).
