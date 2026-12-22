# 0049 -- stage-1-implementation-audit

## Work contract

```markdown
#### stage-1-implementation-audit (optional)

The [closing audit](../guide/planning-workflow.md#closing-implementation-audit) of Stage 1: the
standalone recovery of `scanned-book-recovery` and the source ontology and knowledge graph of
`pdf-source-ontology`. Each task proves its own stage; what none can see is the stage against its
spec -- a property two tasks each assumed the other owned, an ontology span that a reviewer
decision or a re-recognition moved, or a seam whose fixture agreed with itself but not with the
release run, the queue review, and the Obsidian and ontology reviews. The
[recovery audit record](records/0036-scanned-book-recovery-scanned-book-recovery-implementation-audit.md)
is this audit's baseline for `scanned-book-recovery`: its property-to-test map, seam review, and
whole-scan runs at hybrid stage versions 4 and 5 and on the MinerU GPU profile.

- Serves: `pdf-source-ontology` -- [Source-grounded ontology](../design/spec.md#source-grounded-ontology)
- Agent status: CLEAR
- Requires: `book-ocr-first-release`, `book-ontology-vault-review`
- Dependencies: Agent support: fixtures and injected fakes; a finding that needs a GPU run becomes a
  task in the owning group. The prerequisite chain reaches every required Stage 1 task. The
  limitations the queue review, the Obsidian checklist, the ontology vault review, and the release
  record find are this audit's input, measured against the map in record 0036.
- User-visible outcome: every load-bearing property of
  [Scanned book recovery](../design/spec.md#scanned-book-recovery),
  [Source-grounded ontology](../design/spec.md#source-grounded-ontology), and
  [Book knowledge graph and domain taxonomies](../design/spec.md#book-knowledge-graph-and-domain-taxonomies),
  and every clause of registry rows 3 and 4, names the test or human gate that pins it; each
  limitation the release gates recorded is a regression fixture or a stated non-goal; the seams
  below are integration-tested.
- Scope boundary: in scope -- the property-to-test map extended to the ontology and graph; a logic
  review of the seams: ontology evidence anchors across a ledger rebuild, a reviewer decision, and
  a correction; concept-id stability under a parameter or engine change; candidate spans against
  markers; taxonomy mappings and corpus grouping against accepted reviewer decisions; the SKOS and
  graph exports and the Obsidian profiles against the export-contract boundary a consumer reads;
  and the redistribution class on every ontology and graph export path, beside the recovery seams
  record 0036 lists; integration tests for each unpinned seam, extending the synthetic book;
  synthetic regression fixtures for the release-gate limitations (never page content); shared
  helpers and module splits inside `src/book_ocr/`. Out of scope -- re-running the pilot or the
  release review, committing any page image or recovered text, and new capability.
- Data and artifact paths: `src/book_ocr/`, `tests/recovery/`, and the audit's task record.
- Execution path: CPU-only inside `make ci`, plus one repeat of the release profile and the
  ontology build over the target scan under `$DATA_DIR` for the release-scale seams.
- Acceptance gates: `make ci` green; the map covers every property and evaluation clause of rows 3
  and 4; each new integration test is shown once in the record to fail with its seam broken on
  purpose; every finding is fixed, routed to a task in the owning group, or sent through the spec
  lifecycle, and listed in the record.
- Documentation target: the [book recovery](current/book-recovery.md) area page and the topic
  pages whose behavior changed.
```

The owner asked on 2026-12-01 to run this audit before its prerequisites leave the plan: run the
end-to-end benchmark on the target scan first, improve recovery quality and the algorithms where
the benchmark shows a defect, prepare every artifact the Stage 1 human-assisted tasks need, and
keep a human gate open only where the owner's judgment can still change the recovery or the
knowledge-graph quality. Where the agent can make the judgment better than a person, the agent
makes it and records it. Where the owner can help by running other models, the gate becomes a
mutual research task. The host is the ASUS V16 laptop with the 8 GB GeForce RTX 5050 Laptop GPU and
16 GB RAM; the reference book is the 1,067-page aerospace engineering handbook scan under
`$DATA_DIR/books/`.

## Implementation and decisions

The owner's request extends the task's scope boundary, which leaves the pilot and the release
review out: this pass re-reads the pilot with the release-candidate engine, re-runs the whole
book on the GPU, and changes recovery code where the benchmark found a defect. No new capability
was added; each fix restores a promise the specification already makes.

### Benchmark first: where the release candidate failed

The pilot reference is the 25-page frozen pilot of the 1,067-page aerospace engineering handbook
scan, as the agent block check of [record 0041](https://github.com/volod/book-ocr/blob/v2.0.0/docs/impl/records/0041-scanned-book-recovery-book-pilot-agent-block-check.md)
left it (checker of record: Codex; no page accepted yet). Scored against it with the current
scorer, the MinerU Standard release candidate read well on ordinary pages (CER 0.000 on both
`normal` pages) and failed on three page groups:

| Page group | Pilot pages | CER before | Cause |
| --- | --- | --- | --- |
| Upside-down scans | PDF 131, 132, 135 | 0.73, 0.58, 7.83 | The engine read the page as scanned; `signals` had measured the 180-degree turn, but no engine stage used it |
| Back-of-book index | PDF 1006, 1007, 1017 | 0.37, 0.84, 0.94 | Finding 1: the middle-JSON parser wrote MinerU's nested index lines as their Python representation |
| Dense formulas, large tables | 258, 963, 966, 977, 979 | 0.06-0.27 | LaTeX form (`aligned` against `array`, spaced digits) and table footnotes kept inside the grid; not misreadings |

The whole-book structure of the same run had 650 of 1,067 pages on a fallback printed-page
mapping, 523 of them `unnumbered` from PDF 544 to the end (Finding 2).

### Findings and fixes

1. **MinerU nested lines (fixed).** MinerU 4.2 writes an `index` or `list` column as boxless
   `text` items that each hold a span list. The parser's boxless fallback joined them with
   `str()`. On the target scan that hit 117 blocks on 39 pages -- the whole index (PDF
   1002-1037), the contents (PDF 6-9), and PDF 354 -- 364,841 characters of
   `[{'type': 'text', 'content': ...}]` in the ledger, vault, corpus, and ontology evidence. An
   earlier task had taught the index reader to parse the dump (`render/index_segments.py`)
   instead of fixing the parser. `engines/parse_middle.py` now reads a nested line as a line.
   Because the parser's output changed for the same engine files, `engines/parse_common.py`
   gives the `files` parser revision 2 and the engine stage digests it (`parser_revision`), so
   a cached reading parsed by the old code is read again, not reused (cache-key completeness).
2. **Printed-page mapping (fixed).** Two defects compounded. The folio band was a fixed top 10%
   of the image, but this scan's text block drifts down to 20% on many pages, so MinerU's
   page-number blocks there were ignored. And the scan repeats chapter 17 (PDF 544-577 re-read
   printed 493-526), lacks chapter 18 (printed 527-564), and appends a second copy of chapter 5
   (PDF 1046-1067, printed 83-104); the single monotone fit could not resume after the first
   backward jump. `structure/furniture.py` now follows each page's own text block, and
   `structure/folio_chain.py` fits a series that may break where the scan lacks or repeats
   pages, at a cost of four observations a break, recording each break as a `folio-break`
   conflict (a new conflict kind in `book-ocr.document-structure`, schema regenerated in place
   before the first release). A section number read without its point (`173` for 17.3) beside
   an accepted folio no longer makes the real page 173 an ambiguous folio.
3. **Index and preface titles (fixed).** With the header band following the page, the
   running header `Index` would also swallow the index's own title; before, a header below the
   fixed band had made one `Index` chapter per index page (30 of them on the target scan). A
   front-matter name is now a heading and never running-header text, and the same typographic
   heading repeated with no heading between is one section (`structure/headings.py`).
4. **Section headings with a comma or a parenthesis (fixed).** A numbered title holding a comma
   or a parenthesis was refused as a possible table cell. MinerU labels 636 numbered lines of the
   target scan as headings; the rule refused 59 of them, mostly major sections -- `3.2 ... (SCS)`,
   `3.3 ... (Step 1)`, `4.2.2 Tasking, Scheduling, and Control` -- so chapter 3 read as 3.1 twice
   and then 3.4.1 under 3.1. A title of words may now hold them, a parenthetical's words do not
   count toward the eight-word limit, and a chapter opening's own stacked list of its sections
   is contents, not headings (`structure/section_lists.py`). On the same ledgers 591 of the 636
   are accepted, sections fall from 179 to 165 (the list duplicates are gone) while subsections
   rise from 404 to 434, and chapter 3 reconstructs as 3.1-3.5 with their subsections.
5. **Upside-down pages (fixed).** The engine-stage option `upright: true` reads a page that
   `signals` measured as turned from the render turned upright by that exact quarter turn and
   maps every box back (`stages/engine_image.py`). The turn enters the page's digested
   parameters only when it is not zero. The release-candidate profile
   `samples/aerospace-engineering/provisional-mineru-standard.yaml` sets it.
6. **PDF-reading engines ignored the variant (fixed).** MinerU and Docling open the one-page
   PDF, not the request image. The stage always wrote the source page there, so a
   non-original variant was read from the original pixels while its boxes were mapped back
   through the variant's map -- a coordinate-frame seam record 0036 had pinned only for
   image-reading engines. The engine now receives a PDF of the image it is mapped from.
7. **Resolved lane omitted printed table captions (fixed).** MinerU keeps a table caption in
   the table's structure and the vault prints it, but the scorer's resolved lane did not submit
   it, so the benchmark under-credited what a reader sees (`metrics/resolved.py` now uses the
   vault's own `emitted_caption`).
8. **Ontology proposal ids moved with the section cap (fixed).** A proposal id digested its
   first span's character offset in the projected document. A different section cap moved every
   offset, so 7 of the planted book's 8 proposal ids changed while concept, alias, and
   relationship ids held. A proposal id is now its claim and the printed block of its first
   span, the rule mapping ids already followed; the same claim twice in one block is one
   proposal with both spans (`ontology/book.py`).
9. **The comparison read a hand-made accepts file (fixed).** Finalization writes the
   `book-ocr.pilot-acceptance` record, but `book-ocr compare` read only a separately written
   `accepts.json`: two records of one decision, and nothing tied the scored reference bytes to
   the accepted ones. `compare/inputs.py` now reads the finalized record too and refuses a
   reference whose page digest differs from the one it accepted.
10. **The scorer took minutes (fixed, exact).** Scoring 25 pilot pages took about 3.5 minutes
   a lane: two pure-Python O(n*m) dynamic programs (78 s for three pages, 45 s in the alignment
   and 32 s in the distance). The distance is now the bit-parallel Levenshtein recurrence, and the
   alignment computes only the band `|row - column| <= distance`, outside which no cell lies on
   an optimal path. Both reproduce the old results exactly; three pages now take 4.9 s.
11. **Ontology and graph exports carry no redistribution class (routed).** The ontology
    record, the knowledge graph, and the SKOS Turtle hold printed labels and definitions, and
    none records the class the corpus projection stamps on every document. Inside the run and
    the vault they are the operator's local renderings, as the vault is (record 0036, Finding
    2); the consumer export of them is the knowledge package. The package task's acceptance now
    requires the class on every member, the ontology, graph, and SKOS members included.
12. **Recognition cross-check flag ids digest document offsets (stated).** A flag's id includes
    its evidence rows with their offsets. The queue builds flags under one section cap, so the
    ids are stable for the queue that records their verdicts; a verdict does not carry over to a
    queue rebuilt under another cap. Recorded as a limitation, not changed.
13. **The installed wheel could not import its own projection API (fixed).** The release smoke
    (`tests/wheel_smoke.py` in a fresh Python 3.12 venv) failed at import:
    `from book_ocr.project.build import project_corpus`, the documented entry point, closed the
    cycle `project.build` -> `render` package -> `render.build` -> `ontology` package ->
    `ontology.source` -> `project.build`. The package `__init__` files exported their entry
    points eagerly, so importing any small `render` helper loaded the whole vault and ontology
    stack. The test suite imports in another order and never saw it; the smoke had not run
    since the ontology tasks. `project`, `render`, and `ontology` now export lazily
    (`support/lazy.py`), and `tests/recovery/test_public_import_order.py` imports every public
    entry module first in its own interpreter. The smoke now also publishes the planted
    ontology and graph through the installed API and commands, and reads the native, raster,
    and mixed controls through the installed hybrid route, as the release gate names.

The pilot reference itself was checked by a second model family. `book-ocr pilot-review
sample-confirmed` (new) draws a seeded sample of the first check's confirmed fields; seed 0
drew 30 (16 text, 12 flow, 1 caption link, 1 printed page) across 8 page classes. Claude Opus
5.5 re-read each against its scan crop and found no disagreement: 30 of 30 agree, a one-sided 95%
upper bound of 9.5% on the confirmed-field error. Every word on which the reference and the
improved MinerU reading disagree was then checked on the scan; the reference was right in each
case checked (`Papoulis`, `attitude computation error`, `loss of vehicle`, `291-293`, `955`,
`438`, `263`). MinerU's readings of the first six (`Papoulin`, `altitude`, `velocity`,
`291-291`, `953`, `418`) are silent misreadings: no marker or queue entry shows them, because
MinerU reports no confidence. A first measurement for `book-silent-misreading-routing`: the
pilot read again with RapidOCR 3.10.0 lines merged under MinerU's regions (MinerU's readings
reused, 2 min 13 s on the CPU) opened 2,261 unresolved spans on the 25 pages. They covered 34%
of MinerU's words and 20 of the 69 word errors a word alignment against the checked draft
finds: 0.4% precision. Resolution keeps a letter disagreement as the primary reading, so
`velocity` for `vehicle` is not even among them. A second reader needs an adjudicator before it
can route anything. Two Ka-band index numbers at the curved gutter
of PDF 1017 stay unsure at scan resolution. Writing the page acceptances was refused to the
agent by the session's permission classifier; the owner records them
([handoff](#handoff)).

### Seam review

The recovery seams of record 0036 hold, with two additions found by the benchmark: the
coordinate frame for engines that read the PDF rather than the image (Finding 6), and the
cache key for a parser change (Finding 1). The Stage 1 seams this task names:

| Seam | Verdict | Pinned by |
| --- | --- | --- |
| Ontology evidence anchors across a ledger rebuild, a reviewer decision, and a correction | Pinned. The record is rebuilt from the current ledger and overlay at every publication; an edit is re-read, and a stale edit is requeued by the overlay rules of record 0036 | `test_a_reviewer_correction_is_rechecked_before_publication`, `test_export_after_resume_preserves_review_and_vault_evidence`, `test_a_stale_reviewer_edit_is_requeued_after_the_ledger_is_rebuilt` |
| Concept, relationship, proposal, and node ids under a parameter or engine change | **Finding 8, fixed.** Proposal ids moved with the section cap | `test_a_section_cap_that_moves_every_offset_keeps_every_ontology_id`, `test_a_section_cap_keeps_every_concept_node_and_source_edge` (new) |
| Candidate spans against markers | Pinned | `test_markers_refuse_partial_matches_and_entire_tainted_blocks`, `test_every_accepted_span_is_resolved_text_in_the_corpus` |
| Taxonomy mappings and corpus grouping against accepted reviewer decisions | Pinned | `test_worksheet_accept_reject_and_republication`, `test_checksum_change_preserves_existing_publication`, `test_cli_groups_only_accepted_reference_memberships`, `test_rebuild_invalidates_one_hub_and_preserves_the_other` |
| SKOS, graph, and Obsidian profiles against the boundary a consumer reads | Pinned | `test_synthetic_graph_matches_planted_gold`, `test_contract_refuses_edges_with_wrong_kind_or_endpoint`, `test_profile_cli_validates_and_repeats_with_the_same_content`, `test_validator_refuses_an_unscoped_profile_link` |
| Redistribution class on every ontology and graph export path | **Finding 11, routed** to `book-kn-knowledge-package` | The package task's acceptance gate |
| Engine frame for PDF-reading engines; parser change and the cache key | **Findings 6 and 1, fixed** | `test_a_pdf_engine_reads_the_variant_it_is_mapped_from`, `test_an_upside_down_page_is_read_upright_and_mapped_back_exactly`, `test_the_middle_parser_revision_is_in_the_mineru_cache_key_only` (new) |
| The finalized acceptance and the comparison | **Finding 9, fixed** | `test_the_finalized_acceptance_record_starts_the_comparison`, `test_reference_bytes_the_record_did_not_accept_are_refused` (new) |

Each new test, shown once to fail with its seam broken -- on the pre-fix tree where the seam
was a real defect, or broken on purpose where it held:

| Test | Failure with the seam broken |
| --- | --- |
| `test_a_boxless_index_column_is_one_block_of_its_lines` | Pre-fix: `assert "[{'type': 't...er ....409'}]" == 'Coriolis for...lorer ....409'` |
| `test_the_middle_parser_revision_is_in_the_mineru_cache_key_only` | Pre-fix: `KeyError: 'parser_revision'` |
| `test_a_scan_that_repeats_and_skips_printed_pages_keeps_every_series` | Pre-fix: `(1, None, 'front-matter') != (1, '11', 'observed')` |
| `test_a_folio_lower_on_the_scan_is_read_and_a_section_number_beside_it_claims_nothing` | Pre-fix: pages below the fixed band were not `observed` |
| `test_an_index_name_atop_every_page_opens_one_section` | Pre-fix: `('Index', 2, 2) != ('Index', 2, 5)`, one chapter per index page |
| `test_a_chapter_that_lists_its_sections_keeps_each_heading_where_its_text_starts` | Pre-fix rules: `[('4', 1, 4)]`, every titled section lost; with only the list rule off, `('4.1', 1, 1) != ('4.1', 2, 2)` |
| `test_an_upside_down_page_is_read_upright_and_mapped_back_exactly` | Pre-fix: `ocr: unknown parameter 'upright'` |
| `test_a_pdf_engine_reads_the_variant_it_is_mapped_from` | Pre-fix: the engine read the source page, mark at `(409, 527, 420, 540)` instead of `(0, 0, 11, 13)` |
| `test_a_table_caption_held_in_its_structure_is_submitted_as_the_vault_prints_it` | Pre-fix: the first block was the table, not its caption |
| `test_a_section_cap_that_moves_every_offset_keeps_every_ontology_id` | Pre-fix: 7 of 8 proposal ids differed |
| `test_a_section_cap_keeps_every_concept_node_and_source_edge` | On purpose: an entity node id that also digests its first document id |
| `test_the_finalized_acceptance_record_starts_the_comparison` | Pre-fix: `acceptance.json is not an accepts record: 12 validation errors` |
| `test_the_banded_alignment_is_the_plain_alignment` | On purpose: a band one cell narrower than the distance |
| `test_a_public_module_imports_first[book_ocr.project.build]`, `test_package_exports_still_resolve` | Pre-fix: `ImportError: cannot import name 'identified' from partially initialized module 'book_ocr.project.build'` |

`test_one_stray_numeral_never_opens_a_break` and `test_without_upright_a_turned_page_is_read_as_scanned`
pass on both trees; they guard the new behaviour's edges.

### Property-to-test map

The `scanned-book-recovery` rows of record 0036's map stand; this pass adds the properties its
fixes touched. The ontology and graph rows are new.

| Property or evaluation clause | Tests | Gate beyond tests |
| --- | --- | --- |
| Printed pages monotone with gaps recorded; a scan's lost or repeated pages are recorded breaks | `test_a_missing_page_number_is_a_gap_in_the_offset`, `test_a_scan_that_repeats_and_skips_printed_pages_keeps_every_series`, `test_one_stray_numeral_never_opens_a_break`, `test_a_folio_lower_on_the_scan_is_read_and_a_section_number_beside_it_claims_nothing` | none |
| Hierarchy only where evidence holds; a front-matter section is one node; a titled section is a heading where its text starts | `test_a_contents_book_reconstructs_exactly`, `test_an_index_name_atop_every_page_opens_one_section`, `test_a_scanned_page_does_not_turn_numbers_and_tall_lines_into_chapters`, `test_a_chapter_that_lists_its_sections_keeps_each_heading_where_its_text_starts`, `test_a_value_list_and_a_unit_cell_are_not_titles` | none |
| Every block traces to its page, including a page read turned and a page read by a PDF engine | `test_an_upside_down_page_is_read_upright_and_mapped_back_exactly`, `test_a_pdf_engine_reads_the_variant_it_is_mapped_from`, `test_rotated_corner_mark_reaches_an_exact_original_crop` | none |
| Stable identity and resumability: a changed parser re-reads | `test_the_middle_parser_revision_is_in_the_mineru_cache_key_only`, `test_a_cache_key_change_reruns_only_the_affected_stage` | none |
| Registry row 3: the pilot scores what the vault prints | `test_a_table_caption_held_in_its_structure_is_submitted_as_the_vault_prints_it`, `test_the_banded_alignment_is_the_plain_alignment`, `test_the_bit_parallel_distance_is_the_plain_distance_on_characters_and_words` | Accepted in record 0050 |
| Registry row 3: the reference is checked block by block, its error measured, and accepted | `test_the_sample_draws_only_confirmed_fields_and_repeats_for_a_seed`, `test_reference_bytes_the_record_did_not_accept_are_refused`, `tests/recovery/test_pilot_agent_report.py` | Accepted in record 0050 |
| Ontology: concepts, aliases, and relationships from printed evidence with page, span, and anchor | `test_planted_concepts_aliases_and_relationships_match_the_gold`, `test_every_accepted_span_is_resolved_text_in_the_corpus`, `test_vault_view_links_every_concept_to_its_evidence` | Assertion audit accepted in record 0063; index sub-entries attached to the wrong heading: `book-index-entry-attribution` |
| Ontology: hierarchy and cross-references apart from domain statements; ambiguous terms keep their senses; unsupported proposals stay in review | `test_unsupported_and_ambiguous_claims_stay_in_review`, `test_glossary_separators_senses_and_trailing_cross_references`, `test_statements_assert_only_plain_declaratives`, `test_statement_ends_must_be_book_terms` | none |
| Ontology: no unresolved span is evidence | `test_a_marker_on_a_block_taints_the_whole_entry`, `test_markers_refuse_partial_matches_and_entire_tainted_blocks` | none |
| Ontology: deterministic on repeat publication; ids stable under a parameter change | `test_publication_repeats_byte_for_byte_after_resume`, `test_a_section_cap_that_moves_every_offset_keeps_every_ontology_id` | none |
| Term candidates: typed, with spans, person names untyped; the proposer adds no planted recall | `test_candidate_precision_and_recall_by_type`, `test_methods_and_evidence_match_corpus_and_vault`, `test_inverted_index_names_are_excluded_with_their_claims`, `test_optional_proposer_adds_no_planted_recall` | none |
| Taxonomy mappings match planted gold, none accepted without review, none for a non-match; schemes add no concept | `test_planted_gold_and_provenance`, `test_book_expansion_has_printed_support_and_excludes_ambiguous_acronyms`, `test_worksheet_accept_reject_and_republication`, `test_csv_and_turtle_refuse_invalid_metadata` | none |
| Recognition cross-check flags planted misreadings and gaps without editing text; off by default below one confirmed error in ten | `test_cli_raises_planted_flags_and_advisory_reviews`, `test_accepted_reference_label_adds_expected_reading`, `test_profile_default_and_missing_structure` | Flag sample in record 0063: 9 of 33 confirmed, all mapping defects; stays opt-in. Mapping gaps into pages the scan holds: fixed in [record 0066](https://github.com/volod/book-ocr/blob/v2.0.0/docs/impl/records/0066-pdf-source-ontology-book-concept-locator-navigation.md) (0 left on the target scan), regression fixtures `tests/knowledge/vault/test_locator_navigation.py` and `tests/recovery/publication/citations/test_page_targets.py` |
| Graph: typed, evidenced edges kept apart; no inferred edge as a source statement; exports parse and repeat | `test_synthetic_graph_matches_planted_gold`, `test_export_after_resume_preserves_review_and_vault_evidence`, `test_contract_refuses_edges_with_wrong_kind_or_endpoint`, `test_a_section_cap_keeps_every_concept_node_and_source_edge` | none |
| Books group only through accepted mappings or a reviewer decision; each book keeps its ids | `test_cli_groups_only_accepted_reference_memberships`, `test_review_membership_and_failed_publication`, `test_rebuild_invalidates_one_hub_and_preserves_the_other` | none |
| Obsidian profiles validate mechanically and never change content | `test_profile_cli_validates_and_repeats_with_the_same_content`, `test_profile_check_reports_damaged_metadata`, `test_tag_dictionary_check_rejects_invalid_entries`, `test_tag_projection_cites_a_cycle_without_putting_it_in_the_dictionary` | Plugin views checked against each plugin's parsing rule in record 0063 (10 of 11 pass; V11 routed to `book-concept-locator-navigation`, fixed in [record 0066](https://github.com/volod/book-ocr/blob/v2.0.0/docs/impl/records/0066-pdf-source-ontology-book-concept-locator-navigation.md), and `book-index-entry-attribution`); app-level views checked in the pinned Obsidian by `make book-obsidian-harness` ([record 0064](https://github.com/volod/book-ocr/blob/v2.0.0/docs/impl/records/0064-scanned-book-recovery-book-obsidian-app-harness.md): 28 of 31 items agree; page-anchor placement and dropped ids fixed in [record 0065](https://github.com/volod/book-ocr/blob/v2.0.0/docs/impl/records/0065-scanned-book-recovery-book-vault-block-anchors.md), regression fixture `tests/recovery/test_block_ids.py` and validation check `unindexed-block-anchor`) |
| Registry row 4: Obsidian view and export agree after resume; SKOS and graph repeat byte for byte | `test_publication_repeats_byte_for_byte_after_resume`, `test_export_after_resume_preserves_review_and_vault_evidence` | none |

### Release checklist findings

The [release checklist](0074-kn-event-horizon-integration-book-ocr-release-finalization.md#release-checklist)
binds these checks to the final build.

| Finding | Regression fixture or non-goal |
| --- | --- |
| Mid-sentence note breaks and missed chapter headings (A21) | `tests/recovery/publication/vault/test_note_continuity.py` covers continuation across pages and note ownership. `test_a_chapter_that_lists_its_sections_keeps_each_heading_where_its_text_starts` covers the recovered heading and its sections. |
| Links land before the page or a figure anchor disappears (A17, V01) | `tests/recovery/publication/vault/test_block_ids.py` and Obsidian plants P14-P17 protect carrier placement and shadowed ids. |
| Index links land on note furniture or stop at a fitted folio (A22-A24, V02) | `tests/knowledge/vault/test_locator_navigation.py` and `tests/recovery/publication/citations/test_page_targets.py` cover fitted, split, repeated, and missing pages. Selecting a line within a paragraph that crosses pages is a non-goal. The anchor opens the passage containing the cited page. |
| Index sub-entries attach to the neighbouring heading (V11) | `tests/knowledge/apparatus/test_index_attribution.py` covers split headings, wrapped locators, and an unlabelled heading that stops attribution. Recovering glued labels with insufficient layout cues, a third index level from flattened lines, unreadable locator tails, and text misread as line numbers are non-goals for these rules. |
| A captionless margin icon is extracted as a figure (A11) | Filtering icons out of the recognition inventory is a non-goal. The figure asset should still show the selected region. The app reports the absent caption. |
| Unmarked equation-number substitutions (A21) | The opt-in cross-check has planted cases in the map above. Detecting all silent recognition errors remains a non-goal for this release. |

### Formal comparison on the accepted reference

On 2026-12-01 the owner recorded the 25 page acceptances by running a script the agent prepared,
which accepts each page's latest agent-checked draft in the name of the delegated reviewer (Claude
Opus 5.5); the session's permission classifier had refused the agent writing them itself. `book-ocr
pilot-review finalize` published the reference with its acceptance record, copied to
`samples/aerospace-engineering/pilot-acceptance.json`; `book-ocr score --acceptance` verifies the
copy against the reference, and the comparison report names the reference digest `aa4cf9ef...`. The
reviewer made no edit to an agent-confirmed field, and the seeded sample above found none to make.

Two more comparison defects surfaced on the way, both fixed:

- **The comparison refused the pre-draft (fixed).** `compare` required every pre-draft formula to
  parse. The pre-draft is the engines' unedited draft, immutable by design, and 13 of its formulas
  needed the agent check's repair (record 0040); the comparison could never run on a real bundle.
  Only the pre-draft's character agreement is read, so the requirement is dropped
  (`test_a_predraft_formula_the_agent_check_repaired_does_not_stop_the_comparison`; pre-fix:
  `pdf page 1 block eq latex does not parse`).
- **The selected config lost the winner's `upright` (fixed).** A manifest lane can now declare
  `upright: true`, and the written profile sets it on every recognition stage when a winning lane
  read pages upright (`test_a_winner_read_upright_writes_an_upright_profile`).

`book-ocr compare` then scored MinerU Standard read upright (the release-candidate pilot run) and
RapidOCR 3.10.0 against the Docling baseline lane; MinerU2.5-Pro and PaddleOCR-VL are listed as
not compared (not installed on the 8 GB host). `negative` is false. Character-error margin over
the baseline, with its page-bootstrap interval:

| Class | Pages | MinerU, upright | RapidOCR |
| --- | ---: | --- | --- |
| Severe curvature | 3 | 0.570 [0.315, 0.818] gain | 0.349 [0.148, 0.565] gain |
| Dense formulas | 3 | 0.598 [0.462, 0.763] gain | 0.337 [0.248, 0.452] gain |
| Large tables | 3 | 0.650 [0.298, 0.854] gain | 0.079 [-0.312, 0.328] inconclusive |
| Labelled diagrams | 3 | 0.247 [0.107, 0.445] gain | 0.080 [-0.103, 0.263] inconclusive |
| Small footnotes | 3 | 0.426 [0.150, 0.809] gain | 0.161 [0.081, 0.295] gain |
| Gutter corner | 2 | 0.394 [0.201, 0.587] gain | -0.126 [-0.478, 0.226] inconclusive |
| Grey background | 2 | 0.719 [0.640, 0.799] gain | 0.082 [0.034, 0.130] gain |
| Landscape | 2 | 0.700 [0.639, 0.761] gain | 0.035 [0.011, 0.059] gain |
| Multi-column | 2 | 0.527 [0.524, 0.531] gain | -0.203 [-0.228, -0.178] loss |
| Normal | 2 | 0.658 [0.344, 0.973] gain | 0.637 [0.300, 0.973] gain, blocked by dangerous substitutions |

MinerU wins every class. Its dangerous-substitution margin is a gain in nine classes and
inconclusive in `normal`, which does not block. RapidOCR, MinerU2.5-Pro, and PaddleOCR-VL win no
class. Every winning lower bound (0.107 and up) clears the reference's measured error bound
(9.5% of confirmed fields). The selected profile -- MinerU Standard, original variant, upright,
every class -- is the provisional profile, so the release-candidate run below stands and nothing
is republished. Model-assisted correction was not evaluated: no local correction model is
installed on this host, so it stays off; the adjudicator models of
`book-silent-misreading-routing` are the same candidates.

### Release-candidate run on the target scan

On 2026-12-01 the ASUS V16 V3607VH (Intel Core 5 210H, 14 GiB RAM, GeForce RTX 5050 Laptop GPU,
8,151 MiB, driver 595.99.02) ran `make book-ocr` with
`samples/aerospace-engineering/provisional-mineru-standard.yaml` over all 1,067 pages of the
1,067-page aerospace engineering handbook scan (SHA-256 `89101813...b7c8`), MinerU 4.2.3
`standard` on llama.cpp's Vulkan backend, reusing render, signals, and classes from the
2026-11-29 run. `layout` read every page again (the parser revision changes its key); on 909
pages the new ledger was byte-identical to that run's, so their `resolve` was reused. 6,402 of
6,402 stages finished, none failed, in 4 h 42 min of wall time with 1.24 GB peak RSS; the session's
CPU work ran beside it, so per-page times are upper bounds. The MinerU process held GPU memory in
2,090 of 2,286 five-second samples, at most 3,046 MiB (device peak 3,110 MiB).

| Check | 2026-11-29 run (record 0036) | Release candidate | Reading |
| --- | --- | --- | --- |
| Printed pages | 417 observed, 650 on a fallback mapping, 523 of them unnumbered from PDF 544 on | 919 observed, 139 gaps, 4 unsure, 5 front matter; 3 `folio-break` conflicts naming the repeated chapter 17, the missing printed 527-564, and the appended chapter 5 | The book's page references resolve past PDF 544 |
| Hierarchy | 71 chapters (30 of them `Index`), 179 sections, 404 subsections | 44 chapters, 167 sections, 435 subsections | One index section; chapter openings' section lists are not headings |
| Contents | 4 contents pages read as 0 entries (list dump) | 194 entries (36 chapters, 156 sections, 2 parts) | 31 entries without a heading, including every chapter 18 entry the scan lacks |
| Structure conflicts | 42 | 159: 74 header, 48 heading without entry, 31 entry without heading, 3 folio breaks, 3 title or page | Each now names a real disagreement; the 483 subsections a chapter-and-section contents cannot list are not conflicts |
| Printed references | 5,785 resolved, 2,541 ambiguous, 3,374 unresolved | 8,450 resolved, 2,549 ambiguous, 1,774 unresolved | 46% more resolved, unresolved halved |
| Vault | 1,218 content notes, 700 figure assets | 1,191 content notes, 698 figure asset files, 1,382 concept notes; validation 0 findings, 4 warnings | Publication intact |
| Corpus | 1,216 documents | 1,189 `local-only` documents | -- |
| Ontology | 1,303 concepts, 6,070 locators (2,419 mapped) | 1,382 concepts, 80 aliases, 6,354 locators (4,942 mapped, every one to a page printing the cited number), 136 sub-entry, 61 related, 1 part-of; 352 proposals | Locator mapping 40% to 78% |
| Graph | 3,591 nodes, 19,850 edges | 3,680 nodes, 23,379 edges | -- |
| Queue | empty | empty; cross-check (opt-in) raised 3,982 flags: 2,457 index-term-absent, 1,412 mapping-gap, 66 acronym-expansion, 47 near-miss, against 5,005 before | MinerU reports no confidence |
| List dump in ledgers | 117 blocks on 39 pages | 0 | -- |

**Content audit (agent, for `book-vault-obsidian-acceptance`).** A seeded sample (seed 0) of the
release run's blocks -- 4 body passages, 4 formulas, a table's first five rows, 3 captions, 3
headings -- read against their scan crops: 15 of 16 correct, including a heading on an
upside-down page read upright and a skewed table whose notes sit in the right rows. One minor
fault: on PDF 320 a list bullet before `P = power = 30 Watts` became a minus inside math.

**Assertion audit (agent, for `book-ontology-vault-review`).** A seeded sample of 12 concepts and
6 relationships: the 9 concepts and 3 relationships whose crop landed on the cited line agree with
the scan (headings, a `see` under Earth, sub-entries under launch environment and reliability);
the other crops missed the line and contradict nothing. Every mapped index locator lands on a page
that prints the number cited. The cross-check flag precision -- the spec's one-in-ten rule --
is not yet measured on this run; the seeded flag sampler is ready.

## Acceptance evidence

Status: **accepted** on 2026-12-01 as an agent task, at the owner's direction. Every gate the
agent can meet is met. The one input only the release gates can supply -- the limitations the
Obsidian app checklist, the ontology view review, and the release record find -- moved, with the
map above as its baseline, to the new human-assisted task `stage-1-finalization`, which lists the
remaining steps for the owner and the agent in order.

| Gate | Result |
| --- | --- |
| `make ci` | Passed on 2026-12-01 on the final tree (format, lint, mypy, complexity, shell lint, documentation links, spec-plan integrity, the closed-research register, 25 schema families with no drift, and the test suite) |
| `make lint-md` | Passed |
| Map | Every property of the three Stage 1 spec sections and every clause of registry rows 3 and 4 names its tests or the open gate it waits on |
| New tests shown failing | Each new integration and regression test above failed with its seam broken -- on the pre-fix tree, or on purpose -- and passes on the final tree |
| Findings | 13 in the findings list and 2 in the comparison section: 13 fixed, 1 routed to `book-kn-knowledge-package`, 1 stated (cross-check flag ids); plus the heading, contents, and conflict-depth fixes measured on the release run |
| Release-scale seams | The release-candidate run, a second publication byte for byte, a cache-only resume, and an ontology rebuilt at another section cap with every id unchanged |
| Wheel smoke | Passed in a fresh Python 3.12 venv from the wheel built on the final tree: recovery with resume, review, vault, projection, the planted ontology and graph through the API and commands, and the native, raster, and mixed controls |

## Handoff

- Before (2026-12-01, start of this pass): 12 tasks (agent lane 6, human lane 6; CLEAR 6,
  HUMAN-GATED 6).
- After the review work: 11 tasks (agent lane 6, human lane 5; CLEAR 6, HUMAN-GATED 4, BLOCKED BY
  HUMAN 1).
- Closing this task (2026-12-01): `stage-1-implementation-audit` left the plan with its now-empty
  agent-lane group, and `stage-1-finalization` (human lane, `pdf-source-ontology`) took over the
  release-gate input. At the owner's choice the two planned releases became one: a release
  candidate, `book-ocr-release-candidate` (replacing `book-ocr-first-release`, after the
  knowledge package), that both consumers pin, and one final release, `book-ocr-release`
  (replacing `book-ocr-knowledge-release`), after the owner's Obsidian checks and both consumer
  verifications. `stage-1-finalization` requires the two review tasks and the final release. 11
  tasks (agent lane 5, human lane 6; CLEAR 5, HUMAN-GATED 5, BLOCKED BY HUMAN 1).
- Writing that release's four prerequisites showed the plan checker read only the first line of
  a field: a wrapped `Requires` lost its tail, and every wrapped `Dependencies` was cut at its
  first line. `quality/plan_model.py` now folds indented continuation lines into their field
  (`test_a_wrapped_field_keeps_its_continuation_lines`; pre-fix: `'`prepare-fixtures`,'`).
  `book-pilot-reference-transcription` is accepted ([record 0050](https://github.com/volod/book-ocr/blob/v2.0.0/docs/impl/records/0050-scanned-book-recovery-book-pilot-reference-transcription.md))
  and `book-review-queue-resolution` closed with an empty queue
  ([record 0051](https://github.com/volod/book-ocr/blob/v2.0.0/docs/impl/records/0051-scanned-book-recovery-book-review-queue-resolution.md)).
  New:
  `book-silent-misreading-routing` (optional, research, owner-assisted). The human tasks that
  remain ask the owner only for what needs their installation or authority.
- `book-vault-obsidian-acceptance`: the release vault, the content audit above, and the app
  checklist `samples/aerospace-engineering/obsidian-app-checklist.json` (19 items, vault digest
  `f381ef4a...`) are ready; a local companion with an `obsidian://` link per item sits beside the
  run evidence under `$DATA_DIR`. The mixed-PDF sample is the wheel smoke's controls.
- `book-ontology-vault-review`: the four profile vaults (each validated with 0 findings), a corpus
  vault of the handbook and the planted companion book (validated; no hub until a mapping is
  accepted), the assertion audit above, and `samples/aerospace-engineering/ontology-view-checklist.json`
  (11 items) are ready. Still the agent's: the cross-check flag measurement against the scan.
  Mechanically, of 1,412 `mapping-gap` flags 312 cite pages the scan lacks, 307 pages it
  repeats, and 726 pages whose folio was fitted rather than read; the near-miss flags are mostly
  ordinary words, so the check stays opt-in.
- `book-ocr-release-candidate` and `book-ocr-release`: release checklist -- `make quality` on the
  release commit; the wheel smoke above; the version (0.1.0 today) and release notes; the owner's
  tag. Proposed notes: the
  fixes of this record, the `upright` engine option, `pilot-review sample-confirmed`, `compare`
  reading the acceptance record, the `folio-break` structure conflict, and the lazy package exports.
- `book-silent-misreading-routing`: the merged-reader measurement above is its starting point; the
  owner's part is running adjudicator models the host does not have.
- `scanned-book-recovery` and `pdf-source-ontology` remain `planned` pending their release gates.
