# Document Citation

A recovered result is identified by a short citation of the book it holds, computed from the
recovered content rather than the file. The promise, the citation form, and the boundary are in
the [specification](../../../design/spec.md#document-citation). Operator steps are in the
[usage guide](../../../guide/usage.md#identify-a-book).

| Command | Writes |
| --- | --- |
| `book-ocr identify RESULT [--language TAG] [--model NAME] [--adopt OTHER]` | `<run>/metadata/document_identity.json`, `<run>/metadata/content_anchors.json`; with `--model`, `<run>/metadata/identity/model-<key>.json`; with `--adopt`, `<run>/identity/declared.json` |
| `book-ocr identify RESULT --assist` | also `<run>/identity/prompt.md` and `<run>/identity/pages/` |
| `book-ocr identify RESULT --proposal FILE` | `<run>/identity/agent-proposal.json`; `<run>/identity/declared.json` when a value enters |
| `make identify-scan RESULT` (`book-ocr scan-identify`) | `<run>/identity/prompt.md`, `<run>/identity/pages/`, `<run>/identity/declared.json` |
| `book-ocr identify-match RESULT RESULT...` | nothing; prints one relation per pair |

A RESULT is a run directory, a quick-start work directory holding one run, or a merge output
directory, as for the multi-scan commands. Identification needs the structure, which
`book-ocr structure` writes. It is not a stage: it never enters a stage key and never changes
recovered text. A rerun over unchanged inputs leaves both records byte for byte as they were.

Shipped: the identity record, the text key, the local rules for every bibliographic field, the
optional local model, adoption, the relations, and the assisted method (`--assist`,
`--proposal`, `make identify-scan`). Not shipped yet: the citation in published artifacts
(corpus front matter, vault folder and properties, package manifest) and the multi-scan
integration. Those are the open `document-citation` tasks in the [plan](../../plan.md).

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
  Italian, Portuguese, and Polish. A statement stands on a line of at most 16 words, so a
  preface sentence that mentions an earlier edition is not read as one.
- **Structured record** (`isbd.py`): a catalog title area with ` / ` and an ISBD-style
  description with a heading, edition area, and publication area. A block without areas whose
  title part holds a sentence break is prose with a slash, such as a contributor's biography,
  and is not read as a record.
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
survives recomputation. Adoption replaces only earlier adopted values: a value the operator
declared or accepted, and a field the operator cleared, stay as they are.

## Assisted method

`src/book_ocr/recovery/identity/assist/` asks an agent and the operator when the scan's text
cannot settle a field. Nothing is sent anywhere by the product.

- **Candidate pages** (`candidates.py`): the pages the local method reads, the front matter
  and the last four PDF pages, including a page whose text was not recovered at all. Their
  digest covers the source digest and each page's number, rendered image, and recovered text,
  so a review decision that rewrites a candidate page makes an earlier proposal stale.
  `--assist` copies each image and text into `identity/pages/`, a folder that can be handed
  over whole.
- **Prompt** (`prompt.py`): `identity/prompt.md` lists the candidate pages, the values found
  so far with their source, and the exact `identity/agent-proposal.json` to write, with the
  digest. The agent copies each value as printed with its PDF page and the quoted line.
- **Checks** (`judge.py`): a proposal whose digest differs is refused whole. A value citing a
  page outside the set, an ISBN whose checksum fails, or a year that is no year is refused. A
  value the cited page's recovered text holds is `agent`; an ISBN counts as held when the page
  prints the same ISBN in any form. Any other value was read from the image alone and is
  `agent-image`. The creators are judged as one list.
- **Fold-in** (`fold.py`): `--proposal FILE` keeps a copy as `identity/agent-proposal.json` and
  declares each `agent` value for a field that holds nothing and that the operator has not
  decided. An `agent-image` value never enters here.
- **Record** (`report.py`): while the stored proposal is current, every proposed value the
  citation does not carry is listed among the rejected candidates, with its reason (refused,
  read from the image and waiting, not yet folded in, or differing from the field's value),
  and the proposal's digest enters the record's inputs.
- **Session** (`session.py`): `make identify-scan RESULT` runs `book-ocr scan-identify`, which
  rewrites the prompt and pages, offers a second opinion when no current proposal exists, and
  shows each field with its evidence, the agent's reading, and the rejected values. The
  operator keeps, accepts the agent's value, corrects, or clears each field. A correction is
  asked again until an ISBN checksum or a year holds, and its page is optional, for a value
  looked up elsewhere. The decisions are written to `identity/declared.json` with `agent`,
  `agent-image`, or `operator` provenance and a note naming the operator, and the identity
  is recomputed. The session answers through the approval session's `Ask` protocol.

## Citation and folder

`cite.py` builds the citation form of the specification, with the text key when the citation
has neither an ISBN nor both a creator and a year, and the unidentified form otherwise. The
vault folder name is the ASCII title words cut at 60 characters, `ed<N>`, the first creator's
family name, and the year, as far as they are known. A result without any field gets the PDF
stem and the first eight hex digits of the source SHA-256 digest. Transliteration uses
`anyascii`, pinned exactly so a folder name does not move with a release; each Han or Kana
character becomes its own syllable.

## Measured on a development scan

Run on 2026-12-11 on the development host's NVIDIA RTX PRO 3000 Blackwell Laptop GPU (12 GB).
The shipped MinerU standard CUDA profile (`samples/aerospace-engineering/mineru-standard-cuda.yaml`)
recovered PDF pages 1-24 of the 1067-page development scan of the target handbook. Its layout
stage used the GPU through MinerU's vLLM server; render, signals, classes, blocks, and resolve
ran on the CPU. All 144 page stages ran in about four minutes. Identification used the rules
alone, with no local model. Claude Opus 5.5 then followed `identity/prompt.md` as the agent and
read the page images, and the operator decided in `make identify-scan`.

| Step | Citation |
| --- | --- |
| Rules before the two fixes | `(JHU/APL), A. P. L., et al. (2011). Space Mission Engineering: The New SMAD (1st ed.). Microcosm Press. ISBN 9781881883159.` |
| Rules after the fixes | `Wertz, J. R., et al. (2011). Space Mission Engineering: The New SMAD. Microcosm Press. ISBN 9781881883159.` |
| After the agent's proposal and the operator's acceptance | `Wertz, J. R., et al. (Eds.). (2011). Space Mission Engineering: The New SMAD. Microcosm Press. ISBN 9781881883159.` |

The first row shows two rule defects that the bibliographic tests had not covered. A
contributor biography on the authors page held ` / ` and was read as a catalog record. A
preface sentence about an earlier edition gave `1st ed.` although the copyright page prints only
a later printing. After the fixes, the title-page rule still took two affiliation lines as names
and missed the editors label. The agent's three editors were confirmed by the title page's
recovered text, so they could not enter on their own while the field held the rules' names; the
fold-in listed them as differing, and the operator accepted them. Its title, subtitle, year,
publisher, and ISBN agreed with the rules. Recomputation then repeated the record byte for
byte. The prompt named 21 candidate pages (PDF 1-17, the front matter, and the run's last
four). The 24 recovered pages gave 11,928 words of reliable text and 75 anchors; the text key
was not compared with another scan here. This is one scan's front matter: other books' title pages
could defeat the name rule in other ways, and the full target-scan run under
`multi-scan-target-run` measures both development scans.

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

`tests/recovery/identity/assist/` runs the assisted method on a planted edition whose recovered
title page lacks its names and subtitle, and whose copyright page names the authors in a line
the rules do not read. A proposal for another candidate set is refused. The authors, which the
copyright text holds, enter as `agent`; the subtitle, read from the image alone, waits; a
misread ISBN and a value citing a body page are refused and recorded. In scripted sessions the
subtitle enters as `agent-image` only when the operator accepts it, a correction is asked again
until its ISBN checksum holds, and an operator's publisher survives a reviewer edit of the title
page that makes the old proposal stale. `tests/cli/test_scan_identify.py` covers `--assist`,
`--proposal`, and `scan-identify`.

Two structure fixes came with this work. A running header in Cyrillic or Han script used to
reduce to an empty key and be dropped (`structure/text.py`). The language guess now takes the
script with the most letters, where any Latin letter used to make a Han text English
(`publication/projection/language.py`).
