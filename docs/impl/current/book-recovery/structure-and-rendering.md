# Structure and the reading vault

The printed page, the hierarchy, and the figure, table, and equation numbers of one scanned book,
read from the block ledger after `resolve`, and the Obsidian vault rendered from that file.

`book-ocr structure` is a command, not a stage. It reads every configured page's ledger, prefers
the resolved text when that text is non-empty, and writes one book-level file. A block's kind is
not an input: a line engine labels every block `body`, and the same pages with every block
relabelled `body` produce the same mapping and the same running headers.

```sh
make book-ocr-structure BOOK_RUN=<run-dir>
```

Exit code 2 is a page whose ledger is still unfinished. A page that failed terminally is included
and contributes no lines. The command prints counts. It does not print the recovered text. A
second run over the same ledgers writes the same bytes.

## Where it lives

| Module | Role |
| --- | --- |
| `src/book_ocr/recovery/document/structure/` | The inference: lines, page numbers, running headers, contents, headings, reconciliation, inventory |
| `src/book_ocr/contracts/structure.py` | The `book-ocr.document-structure` 1.0.0 model |
| `src/book_ocr/cli/recovery/structure.py` | `book-ocr structure` |
| `make/recovery.mk` | `make book-ocr-structure` |

Tests: `tests/recovery/document/structure/test_structure.py`, over synthetic ledgers. No page of a
real book enters git.

The file is `metadata/document_structure.json`. It holds one row per configured PDF page
(`observed`, `gap`, `unnumbered`, or `front-matter`), the running headers, the hierarchy, the
numbering inventory, every conflict, and the PDF pages read as contents.

## How a node is earned

A printed number is a short numeral in the outer corner. The fit keeps a step when the printed
number advances by at most as many pages as the PDF did. An interior page with no numeral is a gap
when the printed numbers kept pace, and an unnumbered plate when they did not. Pages before either
series are front matter. The fit does not invent a number past the series except the single page
touching each end of a pure offset. A hole in the configured pages does not extend a chapter
across the pages that were not read.

When headers win, a single centered footer 1 on a leaf without header numerals also enters
the fit if the first two accepted Arabic header numbers are 2 and 3 on the next two leaves.
This preserves the opening block as evidence even when a later break prevents extrapolation.
See the [opening folio check](../../records/0086-adhoc-opening-folio.md).

The bands follow each page's own text: a folio is read within 7% of the page height below the
page's topmost text line (and above its lowest line for a footer folio), never narrower than
the fixed top 10% and never past a quarter of the page. A running header is read within 4.5%
below that line. A scan whose text block sits lower on some pages than on others keeps its
furniture. Between a top and a foot series, the one whose numerals form the longer fit wins.

A scan can lose printed pages or repeat a run of them. The fit then breaks rather than giving up
on the rest of the book: a step where the printed number jumps further than the PDF did, or
falls back, costs four observations, so it is taken only when the run beyond it is longer, and a
single stray numeral never opens one. Every break is a `folio-break` conflict naming both
observations; the pages between them are unsure. A number the scan repeats is an ambiguous
folio, so a printed page reference to it stays unresolved. A numeral beside the folio the fit
accepted on its page -- a section number read without its point -- claims no folio, and a
numeral the widened band reached on a page with no accepted folio stays a possible heading, as
a bare chapter number opening a chapter does.

A running header is the other short line in the top band, kept when the same text repeats. A
section number there that disagrees with a numbered heading covering the page is a
`header-mismatch`. It does not become a section of its own.

A standalone section title, such as Preface, Index, References, or a term-list title, opens a
section when it appears near the top of a page. A repeated typographic heading with no heading
between occurrences is the same section's page top. Errata, Erratum, Errata Addendum,
Corrigenda, and Corrigendum follow this rule. Their passages keep their own page citations,
and links to the amended pages use the same printed-page resolution as other references.

Contents pages are the page that says so and a following page that is still mostly contents lines.
An entry is evidence. It is never a node by itself. A heading is a numbered line that is words
rather than a table cell, a bare chapter number opening a page, or a standalone section title.
A title may hold a comma or a parenthesis -- `Mission Objectives
and Constraints (Step 1)`, `Budgeting, Allocation, and Flow-Down` -- when it opens with a capital
and keeps at least two words of three letters outside the parenthesis; `(kg)`, `2.1, 3.4`, and `kg,
the dry mass` stay cells and values. A parenthetical's words do not count toward the eight words a
title may have. Three or more numbered lines of one level whose numbers count up by one, stacked
within 4.5% of the page height with at most one line between two of them, are the list a chapter
opening prints of its own sections: contents, never headings, because each section's heading is
where its text starts. A taller line is not a heading. Reconciliation pairs an entry to one heading
by number, title, and printed page, and records every entry with no heading, every heading with no
entry at a depth the contents prints (a contents of chapters and sections never lists a subsection),
and every title or page that disagrees. The node stays on the page where the heading was seen. A
contents column a layout engine reads as one block is read line by line, and a chapter printed as
`2. Title` is chapter 2. Under an `Appendices` title, a line `A Title .... 947` is appendix A.

A chapter opening is often read as one block: the number and title, the byline, and the
chapter's outline. That block is too long to be a heading line. A contents entry that no heading
matched is therefore looked for on the page carrying its printed number, then a page either side
(`src/book_ocr/recovery/document/structure/hierarchy/anchors.py`): the first printed line of a block
that opens with the
entry's number is its heading -- in the top 30% of the page for a chapter (`16 Communications
Payloads`, `Appendix E`, or the bare number), anywhere for a section, and the last such line on the
page, since an opening's outline lists its sections above the first one's heading. The node takes
the contents title, which the opening block does not run together with the byline. A chapter
whose own contents line OCR lost, but whose sections the contents lists, is looked for in the same
way on its first section's page or up to two printed pages before it, with the title the page
prints. An entry with no such line stays a `contents-without-heading` conflict. A recognized
heading whose title is its contents title followed by more words -- the byline or outline its
block also holds -- takes the contents title.

Two kinds of numbered line name a section without opening it
(`src/book_ocr/recovery/document/structure/hierarchy/previews.py`). On a chapter's opening page, a
line numbered under that
chapter is its outline when the contents puts that section more than a page later, or the same
number heads a later line of the chapter. Inside chapter 11, a line numbered `7.1` whose title is
not section 7.1's contents title is a table row, and so are the subsections under it; a section
that repeats an earlier chapter's contents title, as a scan's repeated pages do, stays a heading.
Chapters are anchored first, outlines and rows are dropped, and sections whose only heading was an
outline line are then anchored on their own page.

A node id names the node's level and number under its parent (`book/chapter-17/section-17-1`,
`book/chapter-c`); an unnumbered node is named by its title (`book/chapter-references`). No two
nodes share an id: a numbered node keeps the id its number gives, and a later node that would
take the same id -- a chapter the scan repeats, or a second References section -- takes the next
free `-2`, `-3` in reading order (`book/chapter-17-2`). A chapter number never has a point, so
`chapter-17-2` cannot be a section.

With no headings, the book falls back to page-range children split where the running header
changes. `fallback` is true on a page or a node the evidence did not settle.

Figure, table, and equation numbers come from a caption line, a footer line, or a display number
`(n)`. A page that is a list of those captions does not inventory them as captions on that page.
A line whose number runs on into a lowercase word, such as `Figure 3-1 shows the transfer.`, cites
the item and is not its caption. A resolved block is read as its number text: a number that an
open span touches is `?`, so no folio, section, or caption number is read across the gap
([technical content](uncertainty-and-review.md#technical-content)).

## Evidence

**What ran.** On 2026-11-23, on the RTX PRO 3000 Blackwell laptop host, CPU RapidOCR 3.10.0, no
GPU. The source is the 1,067-page target scan. The slice is PDF pages 1-40 and 290-299 (50 pages).
`structure` then read those ledgers.

**Printed pages.** 42 numerals were read, 5 leading PDF pages are front matter with no numeral, and
3 numerals the engine did not read were filled by the fit: PDF 6 as v, PDF 18 as 1, PDF 23 as 6.
In the body the observed offset is 17 (PDF 19 is printed 2, PDF 40 is printed 23, PDF 290 is
printed 273). In the roman front matter the offset is 1 (PDF 7 is vi, PDF 17 is xvi).

**Hierarchy.** The slice yields the preface on PDF 15-17, chapter 1 on PDF 18-40 with sections
1.1-1.5 and the subsections under 1.2, 1.3, and 1.4, then, after the unread span, subsections
10.6.3 and 10.6.4 and section 10.7 with 10.7.1 and 10.7.2. Section 10.7 carries both a contents
match and the running header. 173 contents entries have no heading on these pages; each is a
conflict, not a node. 22 headings on these pages have no contents entry. One contents title
and one running-header section number disagree with the heading on the page, and both
disagreements are recorded. The inventory holds 97 figure, table, and equation numbers.

**What would overturn it.** An observed body numeral on this scan that is not 17 behind its PDF
page. A heading on these pages that the file omits, or a node whose text is not on that page. A
second run over the same ledgers that is not byte-identical.

**Chapter openings, whole book.** On 2026-12-04 the structure of the 2026-12-02 CUDA run of all
1,067 pages ([full-run evidence](full-run-evidence.md#cuda-run-of-the-branch-code-2026-12-02)) was
rebuilt from its ledgers with the anchoring, outline, and id rules above, with no recognition
rerun. Chapters 16, 20, 22, and 28 and appendices A, B, E, and F are anchored on the page of their
printed number; chapter 30, whose contents line OCR lost, is found from its sections' entries and
holds 30.1-30.6. Twelve section entries are anchored the same way, among them 7.3, which a table
row in chapter 11 had matched before. 29 nodes are gone: 18 outline lines on 11 chapter-opening
pages (three of them on the scan's repeated opening of chapter 17), the 9 numbered rows of a cost
table in chapter 11 (`7.1`-`7.3.4`), and an example document's `3.2.2` and `3.3` in chapter 6.
Each real section they previewed still has its node, and no heading is out of section order.
Nodes went from 649 to 641 and conflicts from 176 to 115; contents entries with no heading from
31 to 12: chapter 18 and its eight sections, which the scan lacks, the Part I and Part III titles
(the structure has no part nodes on this scan), and appendix G, printed "Web only". No two nodes
share an id; before, 49 ids were each held by two to four nodes. A contents chapter whose printed
page holds no line opening with its number -- recognition dropping the number itself -- would stay
unanchored, and an outline line whose section the contents does not list and no later heading
repeats would stay a node.

## Reading vault

`book-ocr render` reads the structure file and the resolved text and writes an Obsidian
vault. It is a command, not a stage. A page with no resolved text becomes one marker and a link
to that PDF page. The command prints the vault path. It does not print recovered text. It refuses
a missing structure, a source checksum that disagrees, or a page list that disagrees.

```sh
make book-ocr-render BOOK_RUN=<run-dir>
```

The default vault is `vault/<book-slug>/` inside the run, where the slug is the folder name of
the run's [citation](citation.md#published-citation); a run without a current identity record is
identified first. `--output` publishes elsewhere.
The renderer stages the complete tree beside the destination and swaps directories atomically
where directory exchange is supported. On other filesystems, it keeps the previous vault as a
rollback directory and restores it before a retry rebuilds the staging tree. A successful retry
clears the staging and rollback directories. Replacing the vault drops files absent from the new
tree, except the top-level `.obsidian/` folder: the app's settings and installed plugins are the
operator's state, so a re-render carries that folder over unchanged
(`tests/recovery/publication/vault/test_settings_folder.py`). Notes or files a plugin writes
elsewhere in
the vault are dropped, as the [Obsidian review guide](../../../guide/obsidian-review.md) warns.
Exit code 2 covers a missing structure, a bad path, or a destination inside the scan's
directory. After publication, render runs [vault validation](#vault-validation) and exits 1
when a check fails.

| Module | Role |
| --- | --- |
| `src/book_ocr/recovery/publication/vault/` | Names, line joining, section files, Markdown, cross-reference links, and publish |
| `src/book_ocr/cli/publication/render.py` | `book-ocr render` |
| `make/publication.mk` | `make book-ocr-render` |

Tests: `tests/recovery/publication/vault/test_render.py`, over synthetic ledgers. No page of a real book
enters git.

The vault renderer verifies the source PDF checksum before publishing. It keeps page paths
and crop coordinates in memory. During publication it copies fallback PNGs byte for byte,
streams a source PDF under the copy policy, and decodes a page on demand for crops with a
one-page cache. Figures and review crops retain the source render's colour channels.
`test_render.py` checks colour crops, exact fallback bytes and refusal of a substituted PDF.

### What a reader opens

The vault holds `00_Table_of_Contents.md`, the figure, table, and equation lists, `content/`,
`assets/`, `review/`, `metadata/`, `source/`, and the ontology's `ontology/`, with
`04_Concepts.md` and `concepts/` when the book prints a glossary or an index, and `05_Pages.md`.
A content note is
one structure node, or one page-range part when the node's resolved text passes 12,000
characters. The cut falls on a
block boundary. A formula, a table, and a figure with its caption stay whole. A paragraph
splits only when it alone passes the cap. Paragraphs with review markers or a word stitched
across columns or pages stay whole. A cut never falls between a passage and the passage that
finishes its sentence ([note boundaries](#note-boundaries)). The length of the PDF link path
does not affect the cut.

A node that resumes after one of its children becomes a later file. Previous and next reach it.
The contents lists the node's first span, including the parts the character cap made. Each note
opens and closes with the same links: the contents, the neighbouring notes, and the PDF page
the note starts on. The page link is a relative path plus `#page=<n>`, counted from 1.

#### Note boundaries

A sentence that crosses a page break reads whole in the note where it starts, or carries a link
each way.

- **Ownership** (`src/book_ocr/recovery/publication/vault/notes/ownership.py`). A block belongs to
  the deepest node whose
  heading it follows. The structure ends a node's page range on the page before the heading that
  closes it -- the next heading outside its subtree -- so the top of that page, above the
  closing heading, still belongs to the node. A section's last sentence that turns the page
  stays in the section's note, and the [flow builder](#logical-content-flow) joins it there.
  Before this rule, that text went to the parent node, and the vault opened a note of the parent
  that held only the end of the section. The closing heading is found by position in the
  hierarchy, not by id.
- **Length splits** (`src/book_ocr/recovery/publication/vault/notes/segment.py`). When the character
  cap closes a part
  before a passage that finishes an open passage of that part, the open passage moves into the
  next part, together with any open passages before it that it finishes in turn. The figures,
  tables, and furniture between them stay in the earlier part. The vault marks some figures as
  ornaments and the corpus does not, so the units between can differ between the two, and the
  moved passages cannot: both cut at the same place, and the corpus citations keep naming the
  vault note and anchor that hold each block.
- **Links** (`src/book_ocr/recovery/publication/vault/text/continuity.py`). Where a heading or a
  span boundary still lies between the two halves, the open passage ends with
  `*Continues in* [<section>, <page label>](<note>#^<page anchor>)`, and the continuation opens
  with `*Continued from* [...]` back to the open passage's page. The links are vault text only;
  the corpus document has neither.

A passage, or a list entry, is open when it does not end in `.`, `?`, `!`, or `:`, the rule the
flow builder joins by. Its continuation is the next passage, past furniture, figures, tables,
asides, footnotes, captions, and, across a note boundary, headings. It starts on the same PDF
page or the next one and opens as the rest of a sentence: lowercase or a number running into a
word, as a flow join requires; a printed citation the reference grammar reads (`Table 21-18 with
...`); or, with no heading between, the rest of a capitalized name the open text ends in
(`Isotropically` then `Radiated Power`). Past a heading a capitalized opening is the section's
own first sentence: chapter outlines and bylines end in a capitalized word. A list, a formula,
or a marker in between ends the search. A list entry whose bullet is followed by a figure or
table number (`- 19-8. Slewing ...`) is a caption whose label was misread as a bullet: it is
passed like a caption and never opens a cut. An index never continues a passage.

Tests: `tests/recovery/publication/vault/test_note_continuity.py` -- a synthetic run whose section
turns the page
above the next heading reads whole and validates, one whose sentence resumes below a heading
carries both links, a length split moves only the open passages, and the openings that are not
continuations. The [CUDA run](full-run-evidence.md#cuda-run-of-the-branch-code-2026-12-02)
has the counts on the target scan.

**Page labels.** Every page label a reader sees gives the book's own page first and the PDF
page beside it: `p. 52 (PDF 69)`, `pp. 52-53 (PDF 69-70)`, `p. v (PDF 6)`,
`front matter 3 (PDF 3)` for an unnumbered page before the first folio, and
`unnumbered (PDF 18)` for one later in the book. A span that crosses numberings names both ends,
such as `front matter 1 to p. vi (PDF 1-7)`. The navigation link, the contents entries of a note's
later parts, the figure, table, and equation lists, the page-image links (`scan p. 52`), and the
concept notes' evidence links all use these labels (`src/book_ocr/recovery/document/structure/folios/page_labels.py`).
Identity stays on the PDF page: the `^pNNNN` anchor and the `#page=` target. A printed folio
cannot be an identity, because a scan can hold pages twice: in the target book PDF 545-577 are
pixel-identical copies of PDF 511-543 (printed 494-526), and PDF 1047-1067 repeat printed 84-104.

**File names.** Every name a reader browses follows one pattern
(`src/book_ocr/recovery/publication/vault/file_names.py`): the part of the book, the section, the
title, the book pages, then the PDF pages.

| File | Pattern | Example |
| --- | --- | --- |
| Content note | `content/<serial>_<part>[_<number>]_<title>_<book pages>_pdf<pdf pages>.md` | `0659_ch17_17-1-1_electro-optical-observation-payloads_p500-503_pdf551-554.md` |
| Page scan | `source/pages/pdf<NNNN>_<book page>.png` | `pdf0552_p501.png` |
| Formula or table crop | `review/pdf<NNNN>_<book page>_b<ord>_<kind>.png` | `review/pdf0795_p778_b0012_formula.png` |
| Figure or table asset | `assets/<chapter folder>/pdf<NNNN>_<book page>_<ord>_<kind>[_<number>].png` | `assets/ch17_observation-payloads/pdf0552_p501_0003_figure_17-5.png` |

The part is `front` for untitled pages before the first chapter, `chNN` for a numbered chapter,
`app-x` for a lettered appendix, the title of an unnumbered one (`preface`, `references`,
`index`), and `book` for untitled pages after the first chapter. A chapter's own note carries
its title without repeating the number. Book pages are `p52` or `pv`, `fm3` for front matter
without a folio, and `un` for an unnumbered page; a range keeps one prefix (`p500-503`) unless
it crosses numberings (`fm1-pvi`). The serial keeps notes in reading order and unique, and the
PDF page keeps two pages with the same folio apart. The review queue's own crops,
`review/<block-id>-s<start>-<end>.png`, keep their names: the queue and its markers read them.

`05_Pages.md`, linked from the contents, lists every PDF page in order with its book page, the
note that holds it (at its `^pNNNN` anchor), its scan, and its
[scan condition](scan-defects.md); a note whose pages have a defect opens with a callout. A
reader with the printed book looks a page up there. `ontology/Ontology_records.md` lists the
machine-readable records in `ontology/`, which Obsidian does not show, with their counts, and
links the concept, proposal, and term-candidate notes.

Front matter holds `book`, `node_id`, `pdf_start`, `pdf_end`, `printed_start`, `printed_end`,
and `review_count`. Printed numbers stay strings, so a roman numeral is not read as an integer.

A numbered target's anchor is its printed number: `^ch-1`, `^sec-1-1`, `^sub-1-2-2`,
`^fig-1-1`, `^tbl-2-1`, `^eq-1-1`. The first block of a PDF page carries `^p0007`. Changing
block ordinals leaves those anchors in place.

Each anchor is written where Obsidian files it
(`src/book_ocr/recovery/publication/vault/block_ids.py`). Obsidian
files a `^name` line under the Markdown section directly above it, and it keeps one id per
section: a later id on the same section replaces the earlier one. A page anchor therefore sits
on a carrier of its own, `<div></div>`, written just before the page's first block. The carrier
is an empty HTML block. Obsidian indexes it and draws it 0 pixels high, so a link to `^p0007`
opens with the page's first block at the top of the view. A numbered target's anchor follows
its item and names the item's last section. When that section already carries an id, or the
item rendered nothing, the anchor gets a carrier too. Anchor names did not change with this
placement ([record 0065](https://github.com/volod/book-ocr/blob/v2.0.0/docs/impl/records/0065-scanned-book-recovery-book-vault-block-anchors.md)).
Putting page anchors on the page's first block instead was rejected: an id is lost on an HTML
line, breaks display math on its closing line, and needs a carrier anyway when the block has its
own id.

A block whose ledger kind is `figure` is one padded asset named by the pattern above, with a
number slug only when the caption association is reliable. The rules are in
[figure assets](formulas-tables-figures.md#figure-assets). Review crops keep the queue's
16-pixel padding. A line engine that labels every block `body` yields the anchors and no
figure crops.

**Hybrid PDF illustrations.** The [hybrid profile](pipeline-and-resume.md#hybrid-pdf-recovery)
adds figure placements from embedded images and from visible non-text ink. The vault reuses
decoded native image pixels when the complete placement matches the render pixel for pixel.
Scanned, vector, clipped, and composited figures use a crop from the source render. The caption
and PDF-page link sit
with the embed, and `metadata/figure_assets.json` records each placement's original-frame
region and the crop or `native-image` origin. If a boundary touches the page edge or nearby
captions compete, the figure can carry a low-confidence marker and a review crop while the
original image and the separate caption text remain visible.

On a page-sized scan, residual print and scan-edge artifacts produce `[!unreadable]` markers
with source crops in both the vault and the review queue. The
[full scan comparison](full-run-evidence.md#full-hybrid-cpu-run) checks those replacements
against the earlier figure proposals and verifies the retained graph crop.

A formula uses the engine's LaTeX when the reading carried it, and the block text otherwise.
The equation number is the engine's printed number, or else the inventory number, as a `\tag`.
A formula below the validity or agreement bar keeps its crop. A table uses the native grid
when the reading carried one: Markdown for one header row and no merged cells, HTML when the
grid needs spans or further header rows, and the page image when HTML cannot hold it. Without
a native grid, a pipe table stays Markdown, an HTML table stays HTML, and other text stays one
column. The rules are in [formulas and tables](formulas-tables-figures.md). A `](` inside
formula math is LaTeX, not a relative link. An image or a wikilink in the same math is still a
link. An unresolved span keeps its review marker. A running header or a printed page number
that structure identified stays in the note, labelled.

The note's order is the span's [logical content flow](#logical-content-flow), not page
geometry: a passage broken by a column, a page, a figure, a table, or an aside is one
paragraph, and a cited table or figure follows the passage that first cites it.

`source/` follows the run's three policies. `symlink` is the default. `copy` writes a read-only
PDF. `reference` writes `source/reference.txt` and points the page links at the PDF where it
already is. `BOOK_PAGE_FALLBACK=1` adds `source/pages/pdf<NNNN>_<book page>.png` and a link on
each note.
The fallback and the source policy leave content file names unchanged.
When a page spans multiple notes, the first note carries the canonical PDF-page anchor and
subsequent notes carry their own local anchors. Page citations in the book open at the first
note. Corpus citations open the note that contains the cited block.

`metadata/render.json` records the slug, the content files, the source checksum, the section
cap, the source policy, the page-fallback switch, `run_dir`, `obsidian_version` `1.15`, and
`pdf_page_fragment` `page`. `run_dir` is how a vault published outside the run finds that run.
Obsidian 0.10.8, released 2021-01-11, introduced
`[[file.pdf#page=3]]`. The 1.15 help for PDF files and for embeds still documents that fragment.
Opening the vault in the app is a later human task.

Every render also writes the book's [source ontology](source-ontology.md): `ontology/ontology.json`,
and, when the book prints a glossary or an index the ontology reads, the `04_Concepts.md` hub the
contents links, one note per concept under `concepts/`, and `review/ontology/proposals.md`. Those
notes link into the content notes and never change them.

| Variable | Meaning | Default |
| --- | --- | --- |
| `BOOK_RUN` | A book-ocr run that already has a document structure | required |
| `BOOK_OUTPUT` | Vault directory | `vault/<slug>/` inside the run |
| `BOOK_SOURCE_POLICY` | `copy`, `symlink`, or `reference` | `symlink` |
| `BOOK_PAGE_FALLBACK` | Set to `1` to write a rendered image of each page | off |
| `BOOK_SECTION_CAP` | Resolved characters in one note. The floor is 200 | `12000` |
| `BOOK_SLUG` | Lowercase ASCII vault name | the citation's folder name |
| `BOOK_REFERENCE_GRAMMAR` | YAML grammar that replaces the handbook cues | the handbook grammar |

Citations are [cross-references](#cross-references).

### Evidence

**What ran.** On 2026-11-23, on the RTX PRO 3000 Blackwell laptop host, render read the 50-page
RapidOCR slice of the 1,067-page target scan: PDF pages 1-40 and 290-299, CPU RapidOCR 3.10.0,
no GPU. The render itself does no recognition and uses no GPU.

**The vault.** 52 content notes and no failed page. 238 review crops. No figure crops, because
the line engine labeled every block `body` and a crop is written only for kind `figure`. The
inventory numbers are anchors on the lines structure named. Section 1.1 is one note, PDF 18-20,
printed 1-3. The untitled front matter is one span in five parts under the 12,000-character cap.
On PDF 19 the column break inside "necessary" is one word again, and the footnote and the
Table/Fig/Eq index line are their own paragraphs. That was the word stitch of this line-engine
render; the [logical content flow](#logical-content-flow) now keeps a line-engine turn apart and
flags it. A second render of the same ledgers matched
the first byte for byte, symlink target included.

**What would overturn it.** A second render of these ledgers that differs by a byte. A block of
kind `figure` on this slice with no crop. A numbered anchor that changes when only the block
ordinals change. An Obsidian release that drops `#page=`: the recorded version and the link
form change together.

### Obsidian app check

`make book-obsidian-harness` works both Obsidian checklists in a pinned Obsidian. It reads what
the app resolves and renders, not the vault files. Obsidian 1.15.1, the four plugins of the
[review guide](../../../guide/obsidian-review.md#6-install-community-plugins), and the Open
Ontologies engine are pinned by sha256. `make book-obsidian-harness-install` downloads them into
`$DATA_DIR`. The AppImage is unpacked with `unsquashfs`, without running it. The check runs in a
Docker container with `--network none` under Xvfb, and a Node driver talks to the app's window
over the DevTools protocol. The driver uses no npm package. Each vault opens as a hardlinked
copy, read-only except for its own `.obsidian/`. The harness is a development tool, never
shipped in the package.

| Path | Role |
| --- | --- |
| `scripts/obsidian-harness/harness.sh` | Install, plant, prepare, check, and summarize |
| `scripts/obsidian-harness/planted_book.py` | Planted vaults from the library's synthetic ontology book |
| `tests/devtools/test_obsidian_harness.py` | Checks that the fixture builder writes its session manifest, with no Docker dependency |
| `scripts/obsidian-harness/driver/` | Session and DevTools client, vault setup, the checks per item kind, and the summary |
| `make/obsidian-harness.mk` | `make book-obsidian-harness-install`, `make book-obsidian-harness` |
| `samples/<book-slug>/obsidian-harness-verdicts.json` | App verdicts beside the recorded ones, plants, and anchor audit, without page content |

A verdict comes from the app's own state:

- the metadata cache's links and block index;
- the sections the reading view renders, with MathJax output, tables, and loaded images;
- the workspace after a link is followed: the PDF viewer's page, the image view, and the flashed
  block;
- the graph renderer, the Bases controller, and each plugin's loaded model, validation result,
  or index.

A checklist anchor that a re-render renumbered rebinds to the notes that open the same PDF
page. The harness answers Obsidian's first-open dialog with "Trust author and enable plugins",
as a person does, and enables only the plugins Obsidian has not loaded. Planted vaults hold a
malformed formula, a broken anchor, a shadowed figure anchor, a page anchor without a carrier,
a cyclic tag dictionary, unparseable Turtle, and an unquoted Ontomark link. Each must fail, and
the failure must carry the evidence its plant produces, so a timeout does not count. A valid
twin of each app item must pass. Each session also audits every block id against Obsidian's
block index: the ids the app drops, the page anchors on their carriers, and the page anchors
filed on the previous page.

**What ran.** On 2026-12-05, on the RTX PRO 3000 Blackwell laptop host (CPU only; the app
renders in software), the harness checked two renders of the target scan. The first was the
2026-12-05 profile vaults and corpus vault of
[record 0063](https://github.com/volod/book-ocr/blob/v2.0.0/docs/impl/records/0063-pdf-source-ontology-book-ontology-vault-review.md)
([record 0064](https://github.com/volod/book-ocr/blob/v2.0.0/docs/impl/records/0064-scanned-book-recovery-book-obsidian-app-harness.md)).
The
second re-rendered the same run with the block-id placement above
([record 0065](https://github.com/volod/book-ocr/blob/v2.0.0/docs/impl/records/0065-scanned-book-recovery-book-vault-block-anchors.md)).
The app
checklist ran on each `core` vault. Ten sessions took about 3 min. Each session refused the
app's update check, so the network was off.

**What it found.**

- On the re-rendered vaults, 30 of 31 items agree with their recorded verdicts. A11 differs as
  recorded: a margin icon with no caption. V11 is judgement.
- A01-A03: the PDF viewer opened PDF 69, 691, and 750, and their screenshots show printed 52,
  678, and 737.
- Every planted failure is reported for its own reason, and every valid twin passes.
- Before the placement fix, Obsidian filed 1,830 of 1,847 page anchors on the previous page's
  last block, and left 392 of 3,897 ids out of its block index, under 729 links. File checks
  passed both, and A17 and V01 failed. After it, all 1,847 page anchors sit on their carriers,
  no id is dropped, and no link targets a dropped id, in each of the four profile vaults. A17
  and V01 pass, and a followed page link opens with the page's first block at the top.
- The guide's graph filter hid 32 notes whose names contain a filtered folder's name. The guide
  now anchors the filter to the folders.

**What would overturn it.** An Obsidian release that indexes a block id on its own line, or
several ids under one block, differently: rerun the harness on the new pin. A planted failure
that passes, or a valid twin that fails.

## Obsidian ontology profiles

Select one profile with `book-ocr render --ontology-profile` or set
`BOOK_ONTOLOGY_PROFILE` on the Make target. Omit it for a plain reading vault.

```sh
make book-ocr-render BOOK_RUN=<run-dir> BOOK_OUTPUT=<vault-dir> BOOK_ONTOLOGY_PROFILE=core
make book-ocr-validate BOOK_DIR=<vault-dir>
```

| Profile | Metadata and files |
| --- | --- |
| `core` | Flat properties for Bases and the core graph, including aliases, evidence, broader, narrower, related, and accepted mapping links |
| `tag-ontology` | Nested native tags and accepted reference facets with `tow/tag-dictionary.json` |
| `open-ontologies` | Linked class notes, inline relation fields, typed entities, and `ontology/book.ttl` |
| `ontomark` | Class, individual, and property notes with quoted link lists and stable IRIs |

The render manifest records the selected profile. All four profiles keep the reading notes in
`content/` byte-identical to a plain render with the same options. The Concepts hub links to
`taxonomy/native/index.md` and the pinned scheme hubs. Reference concept notes represent
reviewer-accepted mapping targets. The mapping review note under `review/ontology/` keeps
every decision state and its evidence together. For Tag Ontology, a concept with a printed
definition uses it as the dictionary description. Other concepts use their printed labels.
Edges that would introduce a broader cycle appear with evidence under `review/ontology/`.
Ontomark's `subclass-of` uses source-asserted broader relations. Index sub-entries, part-whole
relations, and accepted mappings appear as annotations.

Every profile note with properties carries `citation` and `extended_name`. Open Ontologies
also puts `dcterms:bibliographicCitation` on the native scheme in `ontology/book.ttl`.
[Published citation](citation.md#published-citation)

The vault check reads the profile from `metadata/render.json`. It checks flat YAML, ontology
properties and inline relations, quoted links and evidence anchors, the tag dictionary's
references and broader hierarchy, the source citation and extended names, and the Open Ontologies
Turtle labels and scheme citation. The planted fixture checks accepted, rejected and proposed
mappings, metadata failure cases, and byte stability
across a ledger resume and re-render. See the
[task record](https://github.com/volod/book-ocr/blob/v2.0.0/docs/impl/records/0047-pdf-source-ontology-book-ontology-obsidian-profiles.md)
for the full-scan check and the [review guide](../../../guide/obsidian-review.md#7-choose-a-metadata-profile)
for use in Obsidian.

## Logical content flow

Recognized blocks arrive in page geometry: line micro-blocks, column fragments, and paragraphs
that a figure, a table, or a boxed aside cuts in two. One flow builder turns a section span's
resolved blocks into the items a reader meets -- passages, headings, lists, formulas, tables,
and figures with their captions -- and the vault, the corpus, and the pilot pre-draft all read
it. No text is rewritten: an item only names the blocks it is made of, in order.

| Module | Role |
| --- | --- |
| `src/book_ocr/recovery/document/flow/lines.py` | Consecutive body lines of one column as one run; the footnote, bullet, and index-line cues |
| `src/book_ocr/recovery/document/flow/items.py` | Each run's item kind, and a figure or table bound to its neighbouring caption |
| `src/book_ocr/recovery/document/flow/joins.py` | A passage that stops mid-sentence joined to the passage that finishes it |
| `src/book_ocr/recovery/document/flow/geometry.py` | The column foot and head test, and what sits between two fragments |
| `src/book_ocr/recovery/document/flow/place.py` | A cited table, figure, or numbered formula moved after its first citing passage |
| `src/book_ocr/recovery/publication/vault/text/flow_units.py` | The vault and corpus adapter: units, the citation reader, the number each block prints |
| `src/book_ocr/recovery/publication/vault/text/flow_record.py` | `metadata/flow.json` and the render log's flow counts |
| `src/book_ocr/recovery/publication/vault/text/continuity.py` | A passage that a note boundary cuts: moved whole in a length split, or linked both ways ([note boundaries](#note-boundaries)) |
| `src/book_ocr/recovery/document/flow/page.py` | One page's flow on its own, for the pilot pre-draft and the scorer's flow metrics |
| `src/book_ocr/recovery/evaluation/pilot/flow_order.py` | The pilot pre-draft as version 2 reference items, with a note per move and flag |

**Runs.** Consecutive body lines of one column join into a run. A block whose ledger
`paragraph` flag is true joins the next body line only when its text ends in a hyphen. A
layout engine that returns whole paragraphs sets no such flag when no line engine ran beside
it, so the builder reads it from the page: a block's text length times half its height over
its width is near 1 for one line and grows as the square of the line count. A page whose
median body block scores above 3 is a page of paragraph regions, and every body block on it is
finished; so is any block scoring above 8 that ends a sentence. On the target scan 0 of 1,067
pages of the line-engine run and 1,013 of 1,040 pages of the layout-engine run are region pages.
A footnote (a line opening with `*`), a printed bullet (`-` and en dash included), a column
break, an indent after a sentence, a vertical step of more than 1.25 line heights, and the
column's `Table ... Fig. ... Eq. ...` index line (an OCR `'able` or `Bq.` included) each start a
new run. A run is a passage, unless it opens as a footnote, an index line (an aside), or a
bullet; consecutive bullet runs are one list. A body block touching the page's side edge is a
scan speck and passes as furniture. A body line the structure inventory numbers as a figure or
table caption, or one that opens like a caption (`Fig. 22-8.`, `Table 9-1:`), is a caption,
because a line engine labels captions body; caption lines also count as text in the column
foot and head tests. A body line whose
centre lies inside a figure, a table, or a boxed region is a label (an aside), not running
text. A figure and a caption that are neighbours on one page are
one item, and so are a table and a neighbouring caption that names a table.

**Joins.** A passage is open when its last block does not end in `.`, `?`, `!`, or `:`
(closing quotes and brackets ignored); a trailing hyphen is open. Only a passage starts a join:
a list entry often ends without a full stop. From an open passage the
builder looks at the next passage, passing page furniture, figures, tables, asides, and
footnotes, and stopping at a heading, a formula, a list, or a marker. Both seam lines must read
as prose: three or more words, at least 60 percent letters and spaces. The join is one of:

- a **column** turn: the left edge jumps by more than 15 percent of the page and the top does
  not drop, and the head is the foot of its column (no body text below it there) and the tail
  the head of the next (no body text above it there), lining up within 5 percent of the page
  width with the body lines below it in that column;
- a **page** turn: the tail is on the next PDF page, with the same foot and head test;
- an **interruption**: a figure, table, aside, or footnote sits between the fragments on the
  page -- below the head in its column, above the tail in its column, or both in one column.

A join needs paragraph regions on both sides: a block the ledger marks `paragraph`, or a block
on a region page. On a page of OCR lines a figure's labels, a table's cells, and a garbled
column head read like text, and a seeded check of the line-engine run found that geometry and
wording could not tell them from a continuation. There the evidence does not support the join,
so both passages stay apart and the open one is flagged `join-unclear` for the reviewer.

A word broken by a hyphen whose lowercase tail opens the next fragment on the next page, or at
least ten line heights up the next column, skips only the foot test: on PDF 19 the left
column's `neces-` sits above a footnote. The other
column's line on the same row never continues a sentence. The tail must open with a lowercase
letter, or a number running into a lowercase word (`715.2 days`, not the heading `105 Parking`),
and not with a numbered entry (`4.`, `(2)`) or a lone letter other than `a`, which is a word the
scan's edge cut (`n invention` for `An invention`). Any other
opening leaves both passages apart and flags the open one
`join-unclear`, and so does a lone caption between them. Unread ink (an empty unknown block)
between the fragments stops the join, because it may hold the joining words, and so does a
footnote between two lines of one column, which is a misread line (OCR reads a bullet or a
letter as `*`): a footnote prints at a column's foot. Two passages in
one column with only a vertical gap between them never join: that gap is the printed paragraph
break. An index note never joins, because its entries end without a full stop. A page whose
`signals` record an orientation other than upright never joins or moves: its boxes are in the
turned frame, so the engine's own order stands. A finished region there also ends its run at a
trailing hyphen, because the block below it in the scan's frame is not where its word goes on.
The interrupting items follow the joined passage in their printed order.

**Placement.** A table, a figure, or a numbered formula with a known number moves to follow the
first passage that cites it under the [reference grammar](#cross-references), when that
passage holds text on the asset's PDF page or the page before. A running index line a layout
engine folded into a passage is not a citation. An asset no passage there cites stays beside
the passage it was printed with, and one that already follows its citing passage does not
move. A number two assets of the span share moves neither, and a cited one is flagged
`placement-unclear`. A formula that a passage leads into -- one that has not ended its
sentence, `is:` included -- or that a lowercase passage continues is part of its sentence and
stays. The numbers come from the structure inventory's captions and display numbers, or from a
formula's own equation number.

**Where it shows.** The flow is built per section span, so it never crosses a heading. A joined
passage is one vault paragraph and one corpus paragraph, and it is splittable at the section
cap like any paragraph. The note's `^pNNNN` anchor still marks the first unit from each page. The
corpus keeps one citation fragment per block, so a passage across a page break cites both
pages. `metadata/flow.json` lists every item in reading order with its kind, its note, its
joins (`column`, `page`, `interruption`), whether it moved, its flags, and each fragment's
block id, PDF page, and region; it holds no recovered text. The render log adds
`flow <items> items, <joins> joins, <moved> moved, <flags> flagged`.

Tests: `tests/recovery/document/flow/test_flow.py` pins each rule on hand-placed blocks: three
columns and a page in one passage, an interrupting figure and aside, a flagged capital, a
paragraph gap, an index, a table cited before and after it is printed, a citation out of
reach, a bound formula, a shared number, a list, paragraph regions, and each defect named in
the evidence below. `tests/recovery/publication/vault/test_render.py` pins a column turn of OCR
lines staying apart. `tests/recovery/test_logical_flow_run.py` runs the
[planted flow pages](../../../../src/book_ocr/testing/flow_pages.py) -- two columns, three
columns, and one -- through `run`, `structure`, `render`, `project`, and `resume`. Every planted
passage is one paragraph, both cited tables follow their citing passage, the uncited figure
stays between its passages, the ambiguous join stays a flagged separate item, every fragment
keeps its page anchor and region in the vault record and the citation sidecar, the corpus page
spans partition every document, and a re-render after resume is byte-identical. A second
case marks page 2 upside down in its signals record and checks that no join or move touches
it.

### Evidence

**What ran.** On 2026-11-29, on the GeForce RTX 5050 laptop host (8 GB), `render` and
`project` read two full runs of the 1,067-page target scan: the
[MinerU Standard run](full-run-evidence.md#provisional-mineru-profile) (MinerU 4.2.3, layout
only, with `signals`) and a new hybrid run made with the current
[hybrid profile](pipeline-and-resume.md#hybrid-pdf-recovery), which now includes `signals`.
That run reused all 1,067 render, hybrid, blocks, and resolve results of the
[earlier hybrid run](full-run-evidence.md#full-hybrid-cpu-run) and measured `signals` fresh in
9 min 30 s wall time (361 MB peak RSS); both runs record the same 18 upside-down pages, PDF
126-143. Render and projection use the CPU only; no stage used the GPU.

| Run | Notes | Flow items | Joins: column / page / interruption | Moved | `join-unclear` | Render | Projection |
| --- | --- | --- | --- | --- | --- | --- | --- |
| MinerU | 1,212 | 15,813 | 382 / 222 / 77 | 262 (214 figures, 46 tables, 2 formulas) | 106 | 2:23, 288 MB | 1,210 documents, 1:11, 267 MB |
| Hybrid | 1,660 | 55,200 | 0 / 0 / 0 | 21 figures | 181 | 5:16, 921 MB | 1,659 documents, 1:11, 849 MB |

No `placement-unclear` item occurred. Both vaults validated with 0 findings and 4 warnings. A
second MinerU render into another directory wrote the same `flow.json` byte for byte and the
same content notes. A re-render the same day, after a finished region on a turned page stopped
carrying a run across its trailing hyphen
([record 0040](https://github.com/volod/book-ocr/blob/v2.0.0/docs/impl/records/0040-scanned-book-recovery-book-pilot-flow-reference.md)),
gives
the MinerU vault 15,822 items -- 9 hyphen runs on the upside-down pages now stand apart --
with the same 681 joins, 262 moves, and 106 flags, and 0 findings and 4 warnings; the hybrid
vault is unchanged. Region pages: 1,013 of the MinerU run's 1,040 pages with body text, and 0 of
the hybrid run's 1,067, so every hybrid turn is a `join-unclear` flag for the reviewer.

**The scan check.** Seeded samples of 10 joins and 10 moves per run were checked against the
page renders, reading each seam and viewing the fragment crops. Every sample before the last
found something the scan contradicts, and each finding became a rule and a test: a numbered
entry, a colon-led formula, unread ink, diagram labels, table text, the folded footer index, an
upside-down page, a footer echo read as a citation, margin specks, the other column's line on
the same row, a word cut at the scan's edge, a misread footnote, a bullet head, a heading
number, and captions read as body lines. On the hybrid run the line OCR kept producing
continuations out of figure and table text, so joins there now need paragraph regions. On the
final sample (seed 20261207), drawn after the last rule change, the MinerU run agrees with the
scan on 10 of 10 joins and 10 of 10 moves, and the hybrid run, which makes no joins, on 10 of
10 moves. The rounds are in
[record 0039](https://github.com/volod/book-ocr/blob/v2.0.0/docs/impl/records/0039-scanned-book-recovery-book-logical-content-flow.md).

**What would overturn it.** A join or move on a fresh seeded sample of either run that the scan
contradicts. A planted page whose passage the builder leaves split or joins wrongly. A second
render of these runs whose `flow.json` differs by a byte. A corpus document whose page spans do
not partition its text.

## Cross-references

Render links a citation only when one target carries that number. A miss stays the words the
page printed, and the report counts it. The command prints the totals. It does not print the
sentence.

`BOOK_REFERENCE_GRAMMAR` is a YAML file and replaces the handbook grammar entirely. A missing
file, an unknown key, or a grammar with no page cues or no index titles is exit code 2.

The handbook cues are `Fig.` / `Figs.` / `Figure` / `Figures`, `Table` / `Tables`, `Eq.` /
`Eqs.` / `Equation`, `Sec.` / `Section`, `Chapter` / `Chap.` / `Ch.`, and `p.` / `pp.` /
`page`. A comma in place of the period (`Fig,`, `Eq,`) is the scanned form of the figure and
equation cues. Parentheses around an equation number are optional. A comma, `and`, or a dash
joins further numbers, and each number resolves on its own. `Chaps. 3-6` cites chapters 3 and
6. `Chapter 22.1.5` does not cite chapter 22: a dotted tail is not a range. `Fig. 1-1` is one
figure number, because the figure pattern already contains the hyphen. A number that runs into
an uncertainty marker or a corpus marker token is not a citation: `Fig. 12-` before the marker
of an open `3` does not cite figure 12.

A figure, table, or equation is unique when one caption or one display number carries it. A
page-footer echo of that number is the running index line, not a second item. Two captions
with one number stay plain text, and so do several footers with no caption. The report names
those keys. A section or a chapter is unique when one hierarchy node carries that number.

A printed page links when exactly one page of the scan carries that label, read or fitted: the
rule the [scan condition](corpus-projection.md#scan-condition) counts a repeat by. A fitted
folio is one the structure did not read but that the read folios on both sides fix (status
`gap`); its link
works like a read one, the projection marks it `fitted`, and the Pages map labels it. Two pages
with one label stay plain, and so does a printed page the scan lacks. A numeral another page also
showed (the structure's ambiguous folios) does not block a label the folio series settled on one
page; a listed label no page carries stays ambiguous. The link opens the note where the page's
printed text starts: a note cut at the section cap can close on the next page's running header
and folio, and its anchor for that page would land on furniture, so the link takes the next
note's `^pNNNN-note-N` anchor instead. A paragraph that runs onto a page and is cut at the
section cap opens that page in every note it reaches, though the first cut piece may hold none
of the page's text; the vault links the first such note, and the projection, a projected page
citation, and a concept note's locator take the first note whose projected text holds the page.
A mapping gap -- a fitted label no note holds -- stays
plain. The report counts a gap citation under unresolved and under gaps, and warns about gap and
ambiguous citations.

An index note is one whose title matches an index title in the grammar. The handbook title is
`index`. On those notes, a comma list or a dot leader at the end of a line cites a printed page; a
dot leader before a comma list (`Term ....289, 291`) cites every page of the list. Each line of the
index is one entry. (An earlier reader also split a column glued into Python list cells; that text
was a MinerU parser defect, fixed at parser revision 2, and the splitting was retired with it.) The
same tails in any other note stay text. This 50-page slice has no index; the index rule is pinned by
the fixture (`tests/recovery/publication/citations/test_index_terms.py`). The same index lines feed
the [source ontology](source-ontology.md).

The link keeps the cue and wraps the number. `Fig. 1-1` points at `note.md#^fig-1-1`,
`Eq. (1-1)` points at `note.md#^eq-1-1`, and `p. 4` points at `note.md#^p0004`. From a
content note the path is that note's file name, including when the target sits in the same
file. From a list at the vault root the path starts with `content/`. A fenced block, display
math, an existing link, inline code, and an anchor line are not citations.

The vault root holds `01_List_of_Figures.md`, `02_List_of_Tables.md`, and
`03_List_of_Equations.md`. The contents links them. They sit outside the previous/next chain.
A row is the number, a link to that item's own anchor, the printed page when the inventory
has one, and the PDF page. The row does not copy the caption. Two items that share a number
both appear. An empty kind says `None.`

`metadata/reference_links.json` records the grammar name, the counts by kind, the ambiguous
keys, and the gap count. It quotes no sentence and names no run. The vault report repeats the
counts under `## Cross-references`, and `validation.json` carries the same object. A missing
report is a warning.

| Module | Role |
| --- | --- |
| `src/book_ocr/recovery/publication/citations/grammar.py` | The handbook grammar, and a file that replaces it |
| `src/book_ocr/recovery/publication/citations/catalog.py` | Which numbers are unique, ambiguous, or a mapping gap; where each page's printed text opens |
| `src/book_ocr/recovery/publication/vault/notes/link.py`, `index_links.py` | Citation spans, and index tails |
| `src/book_ocr/recovery/publication/vault/notes/lists.py`, `references.py` | The three lists and the count file |
| `src/book_ocr/recovery/publication/validate/report/references.py` | The report section and the gap warning |

Tests: `tests/recovery/publication/citations/test_links.py`. Every reference type resolves on a
fixture. Two figures numbered `1-1` stay plain, and the key is reported. A fitted folio links
and the sidecar marks it; a printed page the scan lacks stays plain. A page split across two
notes links to the note where that page starts. A grammar of one cue replaces the handbook cues.
`tests/recovery/publication/citations/test_page_targets.py` plants a book whose index cites a
read, a fitted, a split, a repeated, a missing, and a settled-ambiguous page
(`tests/helpers/locator_book.py`): the split page links the note that prints its text, the
fitted and settled pages link, and the repeated and missing pages stay plain.

### Evidence

**What ran.** On 2026-11-23, on the RTX PRO 3000 Blackwell laptop host (12 GB), CPU only.
Render read the document structure and the resolved text of the 50-page RapidOCR 3.10.0 slice
of the 1,067-page target scan: PDF pages 1-40 and 290-299. Recognition was not repeated. The
slice has no index.

**Counts.** Resolved 128: chapter 2, equation 10, figure 61, section 19, table 36. Ambiguous
52: equation 23, figure 6, table 23. The ambiguous keys are `equation 1-0`, `figure 1-4`,
`figure 10-314`, `table 1-0`, `table 1-2`, and `table 10-26`. Unresolved 251: chapter 48,
equation 3, figure 21, page 3, section 126, table 50. Mapping gaps left unlinked: 0. The
three unresolved page citations name printed pages this slice does not contain. Most
unresolved section and chapter citations name nodes outside these 50 pages. Five cues of the
form `Chapter` followed by a dotted number stayed plain. No figure cue was linked as a single
digit. The lists hold 26 figure rows, 18 table rows, and 4 equation rows.

**The check.** `book-ocr validate` reported 0 findings and the same two warnings the structure
file already accounts for: 197 structure conflicts, and 3 printed pages that used a fallback.
A second render wrote the same reference report and the same validation file.

**What would overturn it.** A second render of these ledgers whose reference counts differ.
One of those five dotted chapter cues becoming a link. A hyphenated figure number linked as
two numbers. One of the ambiguous keys above linked from prose. A gap citation on a later run
that is neither plain text nor a warning.

## Vault validation

`book-ocr validate` checks one rendered vault and writes the report into that vault.
`render` runs the same check after it publishes. `run` and `resume` run it for each vault
already under `vault/` that has `metadata/render.json` (a vault an earlier release wrote under
`book/` is not checked; render it again). A run with no vault is unchanged, and a
dry run does not check one. The check reads files. It uses no GPU.

```sh
make book-ocr-validate BOOK_DIR=<book-dir>
```

Set `BOOK_RUN` when the vault was published outside its run. A vault inside the run, or one
whose `metadata/render.json` records `run_dir`, finds the run itself.

Exit code `0` means every check passed. Exit code `1` means a check failed, and the command
names the file. Exit code `2` means the directory is not a vault, or the run cannot be read.
The command does not print recovered text.

The report is `metadata/processing_report.md` in the vault. `metadata/validation.json` is the
same outcome, with one record per PDF page. The run directory keeps a separate
`metadata/processing_report.md` for its stages. The two files share a name and live in
different directories.

Every PDF page is completed, failed, or skipped. A selected page with a `^pNNNN` anchor is
completed. A page whose note carries `[!page-failed]` is failed, and that status wins over an
anchor. A page outside the configured range is skipped. Consecutive skipped pages share one
row. `validation.json` lists every page. A selected page with neither an anchor nor a failure
marker fails the check.

Every content note is reachable from the contents. Previous and next name each other, and
walking Next from the first note visits every content note once. The contents Next starts
that chain.

Every relative link, wikilink, embed, and block anchor resolves. Every block anchor is also
one Obsidian keeps where it was meant (`unindexed-block-anchor`). It fails when an anchor line
follows another anchor line, which loses the first anchor. It fails when an anchor line has no
section above it. It fails when a page anchor is not on its carrier, which would file it on the
previous page's last block. A heading fragment uses the
same slug as `make lint-doc-links`. A PDF fragment is `#page=<n>` with `n` inside the source
page count. An image under `assets/`, `review/`, or `source/pages/` is linked from a note, and
every linked image exists. A note whose front matter does not name its PDF pages fails the
check.

When `review/queue.json` exists, each open span marker matches one open queue entry. The match is
the marker kind, the block id, the offsets, and the PDF page. A failed page is matched as a page,
apart from those spans. On a finished run a missing queue is `missing-review-queue` and a queue
that has drifted from the ledger, or whose failed pages disagree, is `stale-review-queue`. Both
fail the check. A run with no page manifest keeps a missing or drifted queue as a warning, and
the markers are then matched to the ledger. Orphaned overlay entries are counted. The count is
not itself a failure. Structure conflicts and printed-page fallbacks are warnings.
The report's Cross-references section repeats the counts render wrote
([cross-references](#cross-references)). A printed-page citation that falls in a mapping gap
is a warning and does not fail the check.

The report lists the configured engines, models, and parameters, the block readings, and the
confidence buckets. A bucket is diagnostic routing evidence, not a probability that the
characters are correct. It also lists the open queue by marker kind and uncertainty class, and
the pages and content types still open for a person. Primary page-class and inferred chapter
tables count selected pages and open entries, including terminal page failures. Pages without a
class record count as unclassified. Pages without a chapter count outside inferred chapters.
When a page opens more than one inferred chapter, the later heading receives the page's entries.

| Module | Role |
| --- | --- |
| `src/book_ocr/recovery/publication/validate/` | The checks and the vault report |
| `src/book_ocr/cli/publication/validate.py` | `book-ocr validate` |
| `make/publication.mk` | `make book-ocr-validate` |

Tests: `tests/recovery/publication/validate/test_check.py`. The clean fixture passes. Each failure
class is a broken copy of that fixture, and the finding names the file.

### Evidence

**What ran.** On 2026-11-23, on the RTX PRO 3000 Blackwell laptop host (12 GB), CPU only. The
vault is the render of the 50-page RapidOCR 3.10.0 slice of the 1,067-page target scan: PDF
pages 1-40 and 290-299. The review queue was built from those ledgers, the vault was rendered
again, and `book-ocr validate` checked it.

**Accounting.** All 1,067 PDF pages are accounted for: 50 completed, 0 failed, and 1,017
skipped because they sit outside `1-40,290-299`. The skipped pages collapse to two rows,
41-289 and 300-1067. The vault has 52 content notes and 0 findings. The manifest records
render, ocr, blocks, and resolve as done on all 50 pages, and 25 of each stage were reused.

**What still needs a person.** The queue holds 238 open `low-confidence` entries, all on
`body` blocks, and no `unreadable` or `formula-table` entry. No uncertainty class is set on
those entries. Orphaned overlays: 0. The report warns that 197 structure conflicts remain
(173 contents entries with no heading, 22 headings with no contents entry, one title
mismatch, and one header mismatch) and that 3 printed pages used a fallback. Those warnings
match the structure file. They do not fail the check.

**Readings.** 5,278 RapidOCR readings, model `3.10.0, PP-OCRv6 small`, variant `original`.
Every reading has a score. The minimum is 0.501 and the maximum is 1.000. The buckets are 0
below 0.50, 131 in 0.50-0.80, 107 in 0.80-0.90, 120 in 0.90-0.95, and 4,920 in 0.95-1.00.
The two buckets below 0.90 sum to 238, the same count as the open queue. The routing cut is
0.9, so a score in 0.90-0.95 is counted and not queued.

**What would overturn it.** A page in this vault with no anchor and no failure marker. A
content note the contents cannot reach. A queue entry with no marker, or a marker with no
queue entry. A second check of this vault that reports a finding. A confidence-bucket total
other than 5,278.

An edited table can carry a leading HTML caption with plain text. The vault and the
numbered inventory read the same decoded caption. A number found only inside a cell
does not supply caption evidence. This lets the table index prefer a corrected title
over a repeated footer on the following page. The technical seam test exercises the
transition from a reviewer edit to the published caption and inventory.
