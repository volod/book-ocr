# Corpus projection

The retrieval rendering of a scanned book. It reads the same ledger and the same document
structure as the [reading vault](structure-and-rendering.md#reading-vault), and it writes the
corpus shape a retrieval project already ingests from a PDF text lane: Markdown documents with a
page-citation sidecar. The vault keeps navigation, front matter, and Obsidian markers for a
person. This rendering keeps the content, and it cites the PDF page of every character. The
files beside each document are the export contract in `src/book_ocr/contracts/projection.py`;
a consumer needs those, `contracts.references`, `contracts.markers`, and the book's
[scan condition](#scan-condition) (`contracts.scan_condition`), and nothing else.

`book-ocr project` is a command, not a stage. It needs a run that already has a document
structure. The redistribution class has no default: a missing or unknown class is exit code 2.
The command prints how many documents it wrote and how many of them revise an earlier text. It
does not print the recovered text.

```sh
make book-ocr-project BOOK_RUN=<run-dir> BOOK_CORPUS=<corpus-dir> BOOK_LICENCE=local-only
```

| Variable | Meaning | Default |
| --- | --- | --- |
| `BOOK_RUN` | A book-ocr run that already has a document structure | required |
| `BOOK_CORPUS` | The corpus directory to write | required |
| `BOOK_LICENCE` | `redistributable` or `local-only`, declared by the operator | required |
| `BOOK_LANGUAGE` | Language recorded on every document | detected from the text |
| `BOOK_SECTION_CAP` | Packed source characters in one document. The floor is 200 | `12000` |
| `BOOK_SLUG` | Lowercase ASCII book name used in vault file paths | the PDF file name |
| `BOOK_REFERENCE_GRAMMAR` | YAML grammar that replaces the handbook cues | the handbook grammar |
| `BOOK_HISTORY` | The publication history to continue: an earlier package, or an earlier projection's `publication-history-<source-sha256>.json` | none: a first publication |
| `BOOK_HISTORY_ID` | The name of a new independent history | `book-ocr:main` |

The output refuses to replace the run directory, and it refuses a directory that overlaps the
source PDF. A second projection of an unchanged ledger writes the same bytes.

## Where it lives

| Module | Role |
| --- | --- |
| `src/book_ocr/recovery/publication/projection/text.py` | Content text: formulas as LaTeX, tables as Markdown, markers as tokens |
| `src/book_ocr/recovery/publication/projection/spans.py` | Page spans that partition the document, and the block citation on each span |
| `src/book_ocr/recovery/publication/projection/identity.py` | The segmentation descriptor, and each document's part and revision keys |
| `src/book_ocr/recovery/publication/projection/history.py` | The publication history, advanced from the one the caller names |
| `src/book_ocr/recovery/publication/projection/write.py` | The Markdown file and its citation, reference, and metadata sidecars, the scan condition, the publication history, and the segmentation descriptors |
| `src/book_ocr/recovery/publication/projection/references.py` | Citation spans, index lines, and the hierarchy place |
| `src/book_ocr/recovery/publication/projection/locations.py` | Printed block offsets and vault target resolution |
| `src/book_ocr/recovery/publication/projection/build.py` | `project_corpus` |
| `src/book_ocr/recovery/publication/citations/index_segments.py` | One printed line per cell of a glued index column |
| `src/book_ocr/contracts/keys.py` | The `bdoc`, `book`, and `bpub` kinds and the file-name codec |
| `src/book_ocr/contracts/publication.py`, `segmentation.py` | The history and segmentation contracts |
| `src/book_ocr/contracts/references.py` | The `book-ocr.references` contract |
| `src/book_ocr/contracts/projection.py` | The sidecar names, the citation record, and the redistribution classes |
| `src/book_ocr/contracts/markers.py` | The marker token and its reasons |
| `src/book_ocr/contracts/scan_condition.py` | The `book-ocr.scan-condition` contract |
| `src/book_ocr/cli/publication/project.py` | `book-ocr project` |
| `make/publication.mk` | `make book-ocr-project` |

Tests: `tests/recovery/publication/projection/test_projection.py`, `test_history.py` in the same
directory, `tests/contracts/test_keys.py`, `tests/recovery/publication/citations/test_links.py`,
and `tests/recovery/publication/citations/test_index_terms.py`, on synthetic books. No page of a
real book
enters git. What a consumer does with the files -- ingest, chunk page metadata, refusing a gold
span over a marker, refusing egress of a `local-only` document -- is that consumer's contract
test, with ingestion covered by the consumer.

## What a document contains

One content file of the vault becomes one corpus document. Furniture stays in the ledger and
out of the text: running headers, page numbers, ornaments, and neighbour-page bleed. The
generated contents, the previous and next links, and the vault's note properties are not
written. A document opens with one front-matter property, its extended name:

```text
---
title: "<heading>. In: <citation> Pages <printed> (PDF <pdf>)."
---

```

The metadata sidecar's `diagnostics.text_start` is the offset where the recovered text begins,
and the [citation page](citation.md#published-citation) has the full form. Every offset in the
citation, reference, and marker records counts from the start of the file, so the projection
without the front matter is the text after `text_start`. A page's `n_chars` counts recovered
text only; the first page span starts at offset 0 and its `text_start` is the document's.
A formula is the same LaTeX the vault emits, including the equation-number `\tag`, and it
does not embed a page crop. A table is Markdown or HTML when the grid is faithful. An
unfaithful table contributes its caption only, because the corpus has no page assets. The
choice is in [formulas and tables](formulas-tables-figures.md). A figure keeps the caption
the page printed.

An unresolved span, an empty block, a blank page, an unread region, a failed page, and a
low-confidence or orphaned reading are a machine token, not a callout:

```text
{{book-ocr-marker:<reason>:<block-id>:<start>-<end>}}
```

The consuming project defines which marker reasons exclude a passage from its gold set.
A span that overlaps one of those tokens is not evidence. `blank`, `low-confidence`, and
`orphaned` stay visible and do not refuse a span. A blank page's token names the page. An
omission token names the unread region. A failed page's token names the page.

The citation sidecar is the existing `llb.pdf-citations` contract, parser `book-ocr`. Its
page spans partition the document, including the gap before a block and the trailing newline.
Each block records its id, its region, the character range of its text, the vault file, the
vault anchor, and any marker's ledger offsets and document offsets. A block with no numbered
anchor cites the page anchor. The offsets are indexes into the document text.

The metadata sidecar is `<document>.md.metadata.json`. `source_system` is `book-ocr`, so the
document takes the acquired lane. `payload_digest` is the source PDF checksum. `language` is
the operator's value or the detected language. `licence` is the class the operator declared.
`document_key`, `document_part`, and
`publication` name the text, its part, and its place in the history; `previous_publication` names
the publication before it and is absent on a first one. `document_citation`,
`extended_name`, `identity_level`, and `text_key` carry the run's identity record.

## Printed references

`book-ocr project` writes `<document>.md.references.json` beside each document, under
the `book-ocr.references` contract at version `2.0.0`. The scan is the vault's catalog and
resolvers, and `BOOK_REFERENCE_GRAMMAR` replaces the handbook cues for both. A resolved
citation records the cited token's offsets in this document and the target block's offsets
in the document that holds that block. An ambiguous key, a mapping gap, and a number with
no target block in the projection stay unresolved and name no target. The reason is
`ambiguous`, `gap`, or `absent`.

An index line records the term's offsets and the PDF pages its printed pages map to. A printed
page maps when exactly one page of the scan carries it, by the vault's
[page rule](structure-and-rendering.md#cross-references); `fitted: true` marks a page whose folio
the structure fitted between read neighbours rather than read, and a resolved page citation
carries the same mark. Index pages and page citations resolve to the first note whose
projected text holds the page, so a page reached by a paragraph cut at the section cap maps to
the note where its text falls. A printed label the scan lacks or holds twice stays on the line
as unresolved. A range
covers every printed page it spans, up to 40 pages, and a longer range keeps its endpoints.
A line of only page numbers continues a term that already has a page list. A sub-entry
records its parent's term offsets when the line is indented under one. When a recognizer glues
an index column into cells of the form `[{'type': '...', 'content': '...'}]`, the projection and
vault read each cell as one printed line. A line that also contains other text stays
one line. The hierarchy path runs from the book root to the document's node and stores each
node's id, level, number, title, and any printed heading block ID. Technical entries record
the precise caption, equation label, or body span and identify the corresponding definition.
Each mapped index page identifies the exact printed token or range that names it.

A consumer that indexes references carries the sidecar with its document and includes it in the
document fingerprint so a changed sidecar can refresh stored references.

## Document keys

Every identifier follows kn-ontology's
[key scheme](https://github.com/volod/kn-ontology/blob/v3.1.0/docs/design/identifiers.md): a label
that says what kind of record it names, a hyphen, and 32 hex characters. book-ocr registers three
kinds in `src/book_ocr/contracts/keys.py`, and kn-ontology's key module derives every one. The
[registry manifest](knowledge-package.md#key-registry-manifest) publishes them as a file.

| Key | Names | Derived from |
| --- | --- | --- |
| `bdoc-<32 hex>` | A document part: one content part of one scan under one segmentation | The source SHA-256, the segmentation SHA-256, the structure node id, and the part index in that node |
| `book-<32 hex>` | A document revision: one exact text of a part | The part key and the SHA-256 of the published bytes |
| `bpub-<32 hex>` | A publication: one occurrence of a revision in a named history | The part key, the history id, the revision key, and the previous publication key |

The document key is the `book` key. The file is the key plus `.md`. Records and evidence spans
carry the key, never the file name, and a reader refuses the file name in its place.

`tests/contracts/identifier_inventory.tsv` declares every place in the package that hashes, derives,
or stores an identifier, with its role. `src/book_ocr/devtools/identifier_inventory.py` refuses an
undeclared one and a content key hashed outside the key module, so a new identifier needs a row.

`segmentation-<sha256>.json` is the descriptor behind the part keys: which source blocks each part
holds, in reading order, and where a paragraph was split. It holds no recovered text, citation,
licence, or run metadata, so a corrected text that keeps the assignment keeps every part key. Any
other assignment is a new segmentation whose parts are all new. A correction that moves the split
point inside a paragraph cut by the section cap is such a change.

## Publication history

`publication-history-<source-sha256>.json` lists the parts, every publication with its
predecessor, and the current publications in reading order. The history to continue is an explicit
input (`--history`, `BOOK_HISTORY`). It is never read from the output directory.

| What changed | What the history does |
| --- | --- |
| Nothing | The publications are reused, and the files keep their bytes |
| One part's text | That part gets a new revision and one new publication; the others are untouched |
| A text returns to an earlier one | A third publication of the first revision, after the second |
| The citation | A new revision for every part, because each document opens with it |
| The segmentation, such as a new first part | New parts with first publications; `continuity` relates each to the earlier parts that held its blocks, and none inherits a history |

A projection into a directory that already holds a history for the source is refused when the
result would drop or fork a published row. Without `--history` it can only repeat the first
publication. A new independent history needs its own `--history-id` and its own directory. The
record itself refuses a key its recipe does not give, two publications with one predecessor, and a
predecessor from another part. A [merged run](multi-scan.md#merge) has its own source checksum, so
its documents are new parts, related to their input scans by the merge plan.

A changed text is a new file, and the earlier file stays on disk, so a gold span accepted against
it still validates. The [knowledge package](knowledge-package.md) carries only the current ones.

Projection writes a new document's sidecars before publishing the Markdown file. A retry fills
in interrupted output before ingestion can discover that document. When a printed reference
points to a revised document, its sidecar can update the target while the citing document keeps
its text and ID. Both outputs share section boundaries and the corpus records the local anchor
when a cited page continues in a second note. A split paragraph contributes its part to each
document once, with character offsets local to that document.

The corpus reads the same [logical content flow](structure-and-rendering.md#logical-content-flow)
as the vault. A passage joined across a column, a page, or an interruption is one paragraph of
document text, and each of its fragments is its own entry in the citation sidecar, with that
fragment's PDF page, block id, region, and character range. A passage that crosses a page break
therefore cites both pages, and a cited table that moved after its citing passage still cites
the page it was printed on. `tests/recovery/test_logical_flow_run.py` checks that the page
spans of every planted document partition its text and that every fragment keeps its region.

## Scan condition

`scan-condition-<source-sha256>.json` beside the documents is one `book-ocr.scan-condition` record
per source (a corpus directory can hold several books, and each keeps its own): every [scan and book
defect](scan-defects.md) the vault tells its reader about, from the same detectors
(`render.scan_defects.scan_condition`), so the vault's callouts and the record cannot disagree. The
projection keeps what the scan holds: a page the scan repeats keeps its text in the corpus, and the
record is how a consumer counts that text once. Its file name ends in neither `.md` nor `.txt`, so
an ingestion that discovers documents by suffix skips it.

| Field | Holds |
| --- | --- |
| `source_sha256`, `page_count` | The source PDF and its page count; no row names a page past it |
| `licence` | The declared class, as on every document's metadata |
| `document_citation` | The run's citation, as in every metadata sidecar |
| `counts` | Rows per kind |
| `defects` | One row per defect, by PDF page and then in the order a reader meets the kinds |

Each row has `kind`, `pdf_page` (where a reader meets it), `severity` (`warning` when content is
lost or misplaced, `info` for a blank or turned page or printed numbers the printer skipped),
and what its kind needs:

| Kind | `other_pdf_page` | `printed_first`-`printed_last` | `title` |
| --- | --- | --- | --- |
| `duplicate` | the first copy, never another copy | - | - |
| `missing-pages`, `skipped-numbers` | the page before the gap | the printed range | - |
| `missing-chapter` | the page before its gap; `pdf_page` is its gap's | the page the contents lists, inside the gap | the contents chapter |
| `unrecognized-chapter` | - | the page the contents lists | the contents chapter |
| `out-of-order`, `repeated-folio` | the page before | - | - |
| `heading-order` | - | - | the heading; `section_before` and `section_after` name the in-order neighbours |
| `blank`, `dark`, `partial`, `turned` | - | - | - (`measure` quotes the dark share or the page size) |

The model refuses a row whose fields do not fit its kind, a duplicate that names a copy, a
chapter outside every gap, counts that do not add up, and rows out of order. A printed page a
consumer cannot find is either inside a `missing-pages` range (not in the scan) or a number
the book never printed (`skipped-numbers`).
`tests/recovery/publication/projection/test_scan_condition.py` covers the record on a planted book
whose scan repeats five pages and lacks three printed pages with a chapter inside them.

## Redistribution

The class is an argument, and it is recorded as `licence` in every document's metadata sidecar
and in the scan-condition record.
The projection makes no licence determination and enforces no egress: a consumer's egress gate
reads the recorded class. Projection refuses an unknown class before writing any file.

The class belongs to the source, not to one text. A projection into a corpus that already holds
earlier revisions of the same source records the newly declared class on those revisions too,
and changes nothing else in their files. A downgrade from `redistributable` to `local-only`
therefore leaves no readable revision of that book marked `redistributable`. The command logs
how many earlier revisions it changed. `test_a_changed_class_reaches_every_earlier_revision`
in `tests/recovery/publication/projection/test_projection.py` covers this.

## Evidence

**What ran.** On 2026-11-24, on the RTX PRO 3000 Blackwell laptop host (12 GB), CPU only.
Recognition was not repeated. `book-ocr project` read the document structure and the resolved
text of the 50-page RapidOCR 3.10.0 slice of the 1,067-page target scan: PDF pages 1-40 and
290-299. The operator declared `local-only`. The section cap was the default 12,000.

**The projection.** 50 documents, 0 revisions, 212,609 characters. The shortest file is 84
characters and the longest is 12,020. The cap counts packed source text, so a rendered file
can run past it by the heading and the trailing newline; one file does, by 20 characters.
The hierarchy on this slice is 2 chapters, 6 sections, and 20 subsections. Every citation
span partitioned its document. 5,177 blocks were cited, each with a vault file and an anchor.
The structure marks 42 blocks as page numbers and 63 as running headers; none of those 105
block ids appeared. No document opened with YAML front matter (this run predates the
extended-name title), and none contained a contents,
previous, or next link, or an Obsidian callout. Every ledger block on this slice has kind
`body`, so the slice did not exercise formula or table rendering. 232 markers were written,
all `low-confidence`. The detected language was `en`. `source_system` was `book-ocr`, and
`payload_digest` was the source PDF checksum. A second projection reported 0 revisions and
left the bytes unchanged.

**What would overturn it.** A second projection of these ledgers whose bytes differ. A
furniture block id in a sidecar. A citation span that does not partition its document.

The fixture, not this slice, pins formula LaTeX, a rendered table, an unresolved marker, the
new file after one admitted correction, and a missing licence.

**Printed references.** On 2026-11-27, on the same host, CPU only. Recognition was not
repeated. `book-ocr project` read the document structure of a 25-page pilot slice of the
1,067-page scan. The operator declared `local-only`, the language was `en`, and the section
cap was the default 12,000. The slice's printed-page map is 8 observed labels, 4 gaps, 11
unnumbered pages, and 2 front-matter pages. The projection wrote 29 documents and 29
reference sidecars, with 0 revisions.

The sidecars record 534 citations: 31 resolved, 5 ambiguous, 2 mapping gaps, and 496 with no
target in this slice. By kind: figure 25, table 24, equation 5, section 26, chapter 16, and
index 438. Both gap citations name printed page 409, which the structure marks as a gap.
Every cue span and every target span is the document text at those offsets. Three documents
are index notes and hold 444 index entries. None records a parent: the recognized lines do
not indent a sub-entry. Fifteen printed pages map, on labels 36 (1), 299 (10), 333 (1), and
456 (3). Those four are among the eight observed labels. The index lines in this slice do
not name the other four (85, 137, 241, 334). 723 printed labels stay unmapped because the
slice does not observe them. A second projection wrote the same bytes.

**What would overturn the reference reading.** A cue or target span that is not the document
text at those offsets. On the synthetic book, a resolved citation whose target the vault
does not link, or a vault link the sidecar omits. A second projection of this ledger whose
bytes differ. A parent recorded on a line that is not indented, or an indented sub-entry
with no parent. A glued column left as one entry, or a line that only mentions a cell split
into cells. The fixture pins the vault agreement, the grammar swap, the indented parent
inside a glued column, the printed range, the gap, and the ambiguous key.
