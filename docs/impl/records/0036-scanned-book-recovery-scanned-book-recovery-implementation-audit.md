# 0036 -- scanned-book-recovery-implementation-audit

## Work contract

```markdown
#### scanned-book-recovery-implementation-audit (optional)

The [closing audit](../guide/planning-workflow.md#closing-implementation-audit) of this
capability. The tasks in both lanes each prove their own stage, and the synthetic book rehearses
the chain once; what none of them can see is the whole against its spec -- a property two tasks
each assumed the other owned, a stage that resolves a value from the page without returning it
from `effective_params`, a seam whose fixture agreed with itself but not with what the full run,
the Obsidian acceptance, and the queue review found.

- Serves: `scanned-book-recovery` -- [Scanned book recovery](../design/spec.md#scanned-book-recovery)
- Agent status: CLEAR
- Requires: `book-ocr-first-release`
- Dependencies: Agent support: fixtures and injected fakes; a finding that needs a GPU run becomes a
  task in this group. The prerequisite chain reaches every required task of this capability; the
  limitations the full run, the Obsidian checklist, and the queue review recorded are this audit's
  input.
- User-visible outcome: every load-bearing property of the spec section and every clause of the
  registry evaluation names the test that pins it; each limitation the real runs recorded is a
  regression fixture or a stated non-goal; the seams below are integration-tested.
- Scope boundary: in scope -- the property-to-test map; a logic review of the seams: cache-key
  completeness of every stage, the coordinate frame from variant to ledger to crop, overlay
  anchoring across ledger rebuilds, id and anchor stability under a parameter or engine change,
  document revisions across re-projections, the projected reference sidecar against the vault's
  links, the export-contract boundary a consumer reads, page-class routing and the engine lease,
  and the redistribution class on every export path; integration tests for each unpinned seam,
  extending the synthetic book; synthetic regression fixtures for the real-run limitations (never
  page content); shared helpers and module splits inside `src/book_ocr/`. Out of scope --
  re-running the pilot, committing any page image or recovered text, and new recovery capability.
- Data and artifact paths: `src/book_ocr/`, `tests/recovery/`, and the audit's task record.
- Execution path: CPU-only inside `make ci`.
- Acceptance gates: `make ci` green; the map covers every property and evaluation clause; each new
  integration test is shown once in the record to fail with its seam broken on purpose; every
  finding is fixed, routed to a task in this group, or sent through the spec lifecycle, and listed
  in the record.
- Documentation target: the [book recovery](current/book-recovery.md) area page and the topic
  pages whose behavior changed.
```

The owner asked on 2026-11-29 to run this audit before its prerequisite, `book-ocr-first-release`,
and to use the 1,067-page aerospace engineering handbook scan as the real-run reference. This
record is that pre-release pass. The task stays in the plan for the input only the release
gates can supply: the limitations the queue review, the Obsidian checklist, and the release
record find.

## Implementation and decisions

### Seam review

| Seam | Verdict | Pinned by |
| --- | --- | --- |
| Cache-key completeness of every stage | **Finding 1, fixed.** A recognition stage copied a sibling's whole-page reading whenever engine and variant matched, outside its own key. Every other stage digests what it resolves: `render` the native resolution, `hybrid` the render resolution and the Tesseract version with its language-data digests, `classes` the thresholds and placement rotation, engine stages the routed engine, variant, and language, `resolve` the class-chosen primary and the page's reviewer decisions, and `correct` the model | `test_audit_shared_reading.py`, `test_the_render_key_holds_the_resolved_resolution`, `test_the_class_file_chooses_the_reading_in_the_cache_key`, `test_language_is_part_of_the_cache_key_and_the_docling_argv`, `test_reviewer_digest_ignores_other_pages` |
| Coordinate frame from variant to ledger to crop | Pinned, including PDF crop boxes and `/Rotate` on the hybrid route | `test_crop_uses_the_dewarp_variant_and_records_the_original_region`, `test_rotated_corner_mark_reaches_an_exact_original_crop`, `test_a_rotated_page_returns_the_mark_to_its_source_pixels`, `test_mixed_resume_publication` |
| Overlay anchoring across ledger rebuilds | Pinned | `test_a_stale_reviewer_edit_is_requeued_after_the_ledger_is_rebuilt`, `test_a_second_engine_orphans_changed_blocks_and_keeps_the_rest`, `test_an_edit_does_not_follow_a_block_whose_id_moved`, `test_orphaned_decision_returns_with_its_old_text` |
| Id and anchor stability under a parameter or engine change | Pinned | `test_block_ids_follow_geometry_not_the_order_engines_finished`, `test_shifted_ordinals_keep_numbered_anchors_and_file_names`, `test_reuse_keeps_each_duplicate_page_its_own_block_ids` |
| Document revisions across re-projections | Pinned; Finding 2 touched it | `test_reprojection_is_identical_and_a_correction_revises`, `test_publication_and_resume_on_a_long_book` |
| Projected reference sidecar against the vault's links | Pinned | `test_the_sidecar_names_the_citations_the_vault_links`, `test_projection_uses_the_vault_grammar`, `test_synthetic_book_reaches_a_validated_corpus` |
| Export-contract boundary a consumer reads | Pinned | `test_schema_export_check_and_regeneration`, `test_contract_reader_refuses_unknown_ids_and_versions`, `test_projected_document_cites_planted_fragments`, `tests/wheel_smoke.py` |
| Page-class routing and the engine lease | Pinned | `test_alternating_classes_open_each_routed_engine_once`, `test_a_changed_class_reruns_only_the_stage_that_routes_on_it`, `test_served_adapter_opens_once_and_closes_on_rejection` |
| Redistribution class on every export path | **Finding 2, fixed.** A re-projection with a new class left earlier revisions of the same source under the old class. The vault carries no class: it is the operator's local rendering, not a consumer export, and the planned knowledge package records the class in its manifest | `test_local_only_is_recorded_and_a_missing_licence_refuses`, `test_a_changed_class_reaches_every_earlier_revision` |

A third seam surfaced while writing the Obsidian review guide. **Finding 3, fixed:** publication
swapped in a fresh tree, so every re-render deleted the vault's `.obsidian/` folder with the
operator's app settings and installed plugins. The review loop -- decide, resume, re-render,
reopen -- lost them each time.

### Fixes

1. `src/book_ocr/stages/shared_reading.py` copies a sibling's reading only when the sibling's
   committed record is `done`, names the same tool, model, effective parameters, and input
   digests, and its outputs still hash to that record. A sibling read in another language, by
   another model, from another render, or changed after its commit is read again. Existing
   stage keys are unchanged, so cached runs stay valid.
2. `src/book_ocr/project/build.py` and `project/identity.py` record the newly declared class on
   every earlier revision of the same source in the corpus. Only the `licence` field of those
   metadata sidecars changes, and the command logs the count.
3. `src/book_ocr/render/publish.py` carries the top-level `.obsidian/` folder into the staged
   tree before the swap. Every generated file still reproduces byte for byte, and other files
   the renderer did not write are still dropped.

Each fix has a regression test that fails on the pre-audit tree, shown once with the fix
reverted:

| Test | Failure with the seam broken |
| --- | --- |
| `test_a_sibling_read_in_another_language_is_read_again` | `assert ['layout'] == ['layout', 'ocr']`: the German request copied the English reading |
| `test_a_sibling_reading_changed_after_commit_is_not_copied` | `assert ['ocr'] == ['ocr', 'ocr']`: the altered sibling file was copied |
| `test_a_changed_class_reaches_every_earlier_revision` | `assert {'local-only', 'redistributable'} == {'local-only'}` |
| `test_rerender_keeps_obsidian_settings_and_drops_other_foreign_files` | `FileNotFoundError` for `.obsidian/app.json` after the re-render |

### Property-to-test map

Each load-bearing property of [Scanned book recovery](../../design/spec.md#scanned-book-recovery)
and its subsections, and each clause of the registry evaluation, names the tests that pin it.
"Human gate" names the open task whose verdict the clause needs.

| Property or evaluation clause | Tests | Gate beyond tests |
| --- | --- | --- |
| Every block traces to its page; furniture, ornaments, bleed kept | `test_every_kind_round_trips_and_a_block_needs_a_page_and_a_region`, `test_neighbour_bleed_contributes_no_body_text`, `test_repeated_ornament_never_becomes_a_figure`, `test_a_bottom_folio_is_labelled_and_a_boxed_aside_is_not_body` | none |
| Raw recognition immutable; correction is an overlay | `test_raw_readings_stay_immutable_and_every_edit_names_its_evidence`, `test_decision_changes_resolved_text_and_leaves_the_ledger` | none |
| Model-assisted correction evidence-constrained; rewrites refused mechanically | `test_a_rewrite_is_refused_and_a_digit_without_the_crop_is_not_admitted`, `test_an_admitted_digit_stays_inside_the_budget_and_needs_evidence`, `test_admitted_edits_reach_both_renderings_and_refusals_become_markers` | none |
| Uncertainty shown, never concealed; confidence is routing evidence only | `test_unreadable_span_is_marked_cropped_and_queued`, `test_every_marker_has_its_queue_entry`, `test_an_omission_a_failed_page_and_a_blank_are_distinct_markers`, `test_low_confidence_is_queued_and_a_sure_reading_is_not`, `test_every_unread_scan_region_is_a_corpus_marker` | none |
| Hierarchy only where evidence holds; printed pages monotone with gaps recorded | `test_a_contents_book_reconstructs_exactly`, `test_no_contents_and_no_numbered_headings_fall_back_to_page_ranges`, `test_a_missing_page_number_is_a_gap_in_the_offset`, `test_an_unnumbered_plate_does_not_advance_the_printed_page` | `book-review-queue-resolution` samples inferred chapters |
| Stable identity and resumability; one failed page fails only itself | `test_resume_after_a_kill_repeats_no_completed_stage`, `test_a_cache_key_change_reruns_only_the_affected_stage`, `test_a_forced_failure_fails_only_its_own_page_and_is_reported`, `test_rerender_is_byte_identical_and_drops_stale_files`, `test_audit_shared_reading.py`, `test_a_repeat_scan_run_keeps_unread_block_ids_and_readings` | none |
| The source is never modified; page links resolve under every policy | `test_source_is_byte_identical_after_a_run_under_every_policy`, `test_each_source_policy_validates`, `test_page_fallback_and_an_oversized_split_validate` | The honoured page-link form: `book-vault-obsidian-acceptance` |
| Tool selection measured; preprocessing keeps thin strokes | `test_stroke_guard_refuses_an_erased_minus_and_decimal`, `test_erasing_either_faint_sign_or_point_refuses_candidate`, `test_a_gain_on_every_page_selects_the_candidate_and_records_who_won_nothing`, `test_no_gain_records_a_negative_and_keeps_docling` | The verified reference: `book-pilot-reference-transcription` |
| Projection markers and language | `test_projection_is_content_with_exact_page_spans`, `test_a_sidecar_without_the_book_language_is_refused`, `test_marker_size_does_not_depend_on_the_vault_pdf_path` | none |
| Printed references as data; ambiguity recorded, never settled by proximity | `test_every_reference_type_resolves_and_the_misses_stay_plain`, `test_the_sidecar_names_the_citations_the_vault_links`, `test_an_ambiguous_index_and_sign_stay_open_in_both_renderings`, `test_a_missing_mapping_does_not_search_the_body` | none |
| Mixed PDFs: route by page and region; hidden, stale, and misencoded text checked | `test_mixed_resume_publication`, `test_visible_pdf_ocr_conflict_is_held_open`, `test_partial_ocr_match_keeps_one_passage_and_raw_fragment`, `test_missing_ocr_keeps_visible_native_and_queues_raster`, `test_real_ocr_cli_paired_controls` | Reviewed mixed sample: `book-vault-obsidian-acceptance` |
| Unreadable or protected input gets a page entry or a diagnostic | `test_pdf_diagnostics_report_protected_and_missing_sources`, `test_an_unfinished_page_is_refused` | none |
| Visual assets: native reuse, source crops, captions, provenance | `test_solid_native_image_can_be_reused`, `test_competing_figure_captions_are_kept_for_review`, `test_wrong_caption_cannot_replace_the_printed_number`, `test_split_figure_is_one_asset_and_names_follow_reading_order` | none |
| Local PDF recognition evaluation keeps the profile without a safe gain | `test_controls_preserve_the_same_visible_content_with_distinct_pdf_encodings`, `test_pdf_evaluation_reports_saved_worker_outputs_and_score_requires_matching_accepts`, `test_a_straddle_keeps_the_existing_lane` | Pilot scoring: `book-pilot-reference-transcription` |
| Library API, mountable CLI, and namespace | `test_mounted_registry_is_used_for_dry_run_resume_and_status`, `test_stage_keys_include_the_stage_record_family`, `test_extraction_era_run_cannot_resume_or_seed_reuse`, `tests/wheel_smoke.py` | none |
| Redistribution class on every projected document | `test_local_only_is_recorded_and_a_missing_licence_refuses`, `test_a_changed_class_reaches_every_earlier_revision` | none |
| Registry: per-class pilot metrics beside the baseline lane | `test_quality_text.py`, `test_quality_structure.py`, `test_quality_resolved.py`, `test_pilot_comparison.py` | `book-pilot-reference-transcription` |
| Registry: dangerous substitutions reported apart, never folded | `test_each_confusion_class_is_one_count_and_the_others_stay_zero`, `test_report_json_has_no_folded_score` | none |
| Registry: correction adopted only on a pilot gain without more dangerous substitutions | `test_the_adoption_report_separates_fixes_from_new_errors`, `test_a_higher_dangerous_rate_blocks_a_character_gain` | `book-pilot-reference-transcription` |
| Registry: a full run accounts for every page, reaches every file, keeps links reciprocal, resolves links, marks every uncertain span | `test_clean_vault_passes_and_the_report_accounts_every_page`, `test_each_failure_class_names_the_offending_file`, `test_every_marker_has_its_queue_entry`, `test_synthetic_book_reaches_a_validated_corpus` | The full hybrid run below |
| Registry: byte-identical re-render after an interruption | `test_synthetic_book_reaches_a_validated_corpus`, `test_publication_and_resume_on_a_long_book`, `test_mixed_resume_publication` | The full hybrid run below |
| Registry: the corpus cites a page for every character and carries exactly the vault's references | `test_projection_is_content_with_exact_page_spans`, `test_oversized_paragraph_projects_each_piece_once`, `test_the_sidecar_names_the_citations_the_vault_links`, `test_every_unread_scan_region_is_a_corpus_marker` | none |
| Registry: the independently installed wheel passes with matching schemas | `tests/wheel_smoke.py`, `test_schema_export_check_and_regeneration` | `book-ocr-first-release` |
| Registry: reviewer verdicts bind to the same release artifacts | none by design | `book-review-queue-resolution`, `book-vault-obsidian-acceptance`, `book-ocr-first-release` |

### Limitations from the real runs

Each limitation the earlier real runs recorded is a regression fixture or a stated non-goal.

| Limitation and source | Disposition |
| --- | --- |
| The MinerU full run had an empty queue because MinerU supplies no confidence ([0029](https://github.com/volod/book-ocr/blob/v2.0.0/docs/impl/records/0029-scanned-book-recovery-book-full-run-on-the-target-scan.md)) | Stated non-goal: book-ocr never invents a confidence. The processing report's confidence table counts each engine's readings without one in its `Missing` column, and disagreement, omission, and marker routing still apply (`test_low_confidence_is_queued_and_a_sure_reading_is_not`, `test_an_omission_a_failed_page_and_a_blank_are_distinct_markers`). Profile choice waits on `book-pilot-reference-transcription` |
| Structure conflicts and fallback folio mappings (0029: 42 and 650) | Visible by design in the report. Conflict and gap handling are pinned by `test_a_running_header_section_number_that_disagrees_is_a_conflict` and `test_a_missing_page_number_is_a_gap_in_the_offset`; their correctness on the book is `book-review-queue-resolution` |
| Ambiguous and unresolved printed references, including printed pages in a mapping gap (0029) | Stated non-goal: never settled by proximity. Pinned by `test_every_reference_type_resolves_and_the_misses_stay_plain` and `test_a_missing_mapping_does_not_search_the_body` |
| Continuation notes holding only a figure and furniture project no document (0029) | Stated non-goal: the corpus is content only. Their pages are cited from neighbouring notes |
| Markers on running headers stay in the vault and not in the corpus ([0034](https://github.com/volod/book-ocr/blob/v2.0.0/docs/impl/records/0034-scanned-book-recovery-book-hybrid-pdf-recovery.md)) | Stated non-goal: furniture is not projected, and its marker stays visible in the vault and queue |
| Figure candidates from page texture and rules on dense index pages (0034) | Measured on the whole book below and routed to `book-hybrid-scan-visual-precision`, accepted in [0038](https://github.com/volod/book-ocr/blob/v2.0.0/docs/impl/records/0038-scanned-book-recovery-book-hybrid-scan-visual-precision.md). The second pass below re-audits that change |
| Curved table rules and joined print still form figure candidates on a scan, as on PDF page 633 (0038) | Stated non-goal for the hybrid route: layout models are out of its scope, and the candidate stays a reviewable figure with its source crop. The release profile is MinerU, whose layout model reads tables |
| Scan-edge ink -- page corners and neighbour-page bleed -- becomes an unread-region marker in the vault, queue, and corpus rather than furniture (0038) | Visible by design: the hybrid route cannot tell clipped print from bleed with certainty, so it shows the region instead of dropping it. The marker carries no body text, and the reviewer settles it from the crop |

### Full hybrid run on the target scan

On 2026-11-29 an ASUS V16 V3607VH (Intel Core 5 210H, 14 GiB RAM, GeForce RTX 5050 Laptop GPU
with 8,151 MiB) ran the hybrid profile, which reads on the CPU only; the GPU stayed idle. It ran
`make book-ocr BOOK_CONFIG=samples/hybrid-pdf/recovery.yaml BOOK_PDF=<scan>` over all 1,067 pages
of the aerospace engineering handbook scan, SHA-256
`89101813d4c695e9f992d540e751c4e2f4b80c6550f24d5d23e1a795383cb7c8`. The scan has no embedded
text. The run used 25-page batches, PyMuPDF 1.28.2 renders at the native 150 dpi in RGB, OpenCV
5.1.0, and Tesseract 5.5.0 with English data. The tree was the audited tree with Fixes 1-3.

| Check | Result | Reading |
| --- | --- | --- |
| Kill and resume | `SIGKILL` after 414 s during PDF page 203's `hybrid` stage left 827 committed stage records and one `.hybrid.partial`. `make book-ocr BOOK_RESUME=<run>` discarded the partial, reused all 827 records, and ran the other 3,441 in 1,704 s. All 827 records kept their SHA-256 | Resume repeats no completed stage on the full book |
| Coverage | 4,268 of 4,268 page stages done, zero failed, zero OCR errors. Every page took the `ocr` route. 114,000 OCR line proposals | Every input page is accounted for |
| Cost | 2,118 s of wall time over the two invocations (35.3 minutes). `hybrid` 1,870 s (1.75 s per page), `render` 216 s, `blocks` 10 s, `resolve` 6 s. Peak RSS 552 MB | A whole-book CPU route that needs no GPU or model server |
| Review queue | 160 s. 66,873 entries: 66,834 low-confidence, 36 formula-table, 3 unreadable, 0 failed pages | 63,197 entries (94.5%) sit on body text, and 58.6% of OCR lines fall below the confidence bar. A queue this size is beyond human review, which is a profile result, not a queue defect |
| Structure | 750 hierarchy nodes, no page-range fallback, 2,154 inventory items, 699 conflicts, 862 printed pages on a fallback mapping | Weaker than the MinerU run's 42 conflicts and 650 fallback folios on the same scan |
| Vault | 339 s with page fallbacks. 1,621 content notes, 3,805 figure assets (379 with a printed caption), 4,904 rejected figure candidates, 66,873 review crops, 1,067 fallback pages. Printed references: 2,945 resolved, 1,844 ambiguous, 1,405 unresolved, 107 in a mapping gap. Validation: zero findings and four warnings, which are those reference, conflict, and fallback counts | Publication and link integrity hold at full scale |
| Corpus | 70 s, `local-only`. 1,611 documents and no revisions. Citation sidecars cover all 1,067 PDF pages and 8,057,994 characters in 2,281 page rows, with 66,314 marker tokens and the class on every document. The 559 queue entries without a corpus marker all sit on running headers or folios. Ten notes with no content text project no document | Every projected character cites a page, and every unprojected marker is furniture |
| Repeat publication | A cache-only `BOOK_RESUME` reused all 4,268 stages in 96 s and revalidated the vault. Re-rendering and re-projecting reproduced all 73,375 vault files and symlink targets and all 6,444 corpus files byte for byte | Publication after resume is reproducible at full scale |

Visual proposals are the one new limitation. The stage proposed 9,770 visuals on 1,057 of 1,067
pages, with 32 to 40 per page on the back-of-book index. Inspection of an index page with its
proposals drawn showed text that OCR did not cover -- dot-leader lines, index entries, the
neighbouring page bleeding in at the edge, and page corners -- classified as figures. An OCR
omission then reads as a picture instead of an unread-text marker. It is routed to the new
optional task `book-hybrid-scan-visual-precision`. The usage guide warns about it until then.

This is coverage, resume, and publication evidence for the hybrid CPU profile on an image-only
scan. It measures no accuracy, because no accepted reference exists. A stage repeated on resume,
a republished file that differs, or a page without an entry would overturn it.

### Full MinerU GPU run on the target scan

The owner pointed out that this host has a GPU and asked for the data to include a GPU run. The
provisional release profile,
[MinerU Standard](../../../samples/aerospace-engineering/provisional-mineru-standard.yaml), had
not run over the whole book under the current library: the namespace change invalidated the
earlier stage keys. On 2026-11-29 the same ASUS host ran it on its GeForce RTX 5050 Laptop GPU
(8,151 MiB, driver 595.99.02). `make book-ocr` selected all 1,067 pages in 25-page batches with
MinerU 4.2.3 `standard` on llama.cpp's Vulkan backend. Other work, including the test suite,
shared the CPU at times, so per-page times are upper bounds.

| Check | Result | Reading |
| --- | --- | --- |
| Coverage | 6,402 of 6,402 page stages completed with no failure in 13,201 s of wall time (3.67 hours). Peak RSS was 1.24 GB | The release-candidate profile covers the whole book on an 8 GB laptop GPU |
| GPU use | The MinerU process appeared in `nvidia-smi --query-compute-apps` in 2,252 of 2,606 five-second samples (86.4%), holding up to 3,044 MiB. Device memory peaked at 3,088 MiB. The 1,067 `layout` calls averaged 11.70 s (median 10.85 s, maximum 81.4 s) | Every page read on the GPU. The 3,000 MB budget in the profile fits with 5 GB to spare |
| Readings | 18,044 block readings, none with a confidence. The review queue is empty | The same reading count as the earlier full run on the 12 GB workstation. The queue measures only the signals this engine supplies |
| Structure and vault | 661 hierarchy nodes, 42 conflicts, 650 fallback folio mappings, 1,218 content notes, 700 figure assets (534 with a printed caption), 98 rejected figure candidates. References: 5,785 resolved, 2,541 ambiguous, 3,374 unresolved, 432 in a mapping gap. Validation: zero findings and those four warnings | Within 0.9% of the earlier MinerU run on every reference count, and identical on notes, conflicts, and fallbacks |
| Corpus | 1,216 `local-only` documents citing all 1,067 pages and 5,661,292 characters in 1,787 page rows | Every page is cited |
| Resume and repeat publication | A cache-only resume under the GPU guards of [record 0037](https://github.com/volod/book-ocr/blob/v2.0.0/docs/impl/records/0037-adhoc-gpu-run-requirement.md) reused all 6,402 stages after its GPU preflight. A second render and projection reproduced all 3,171 vault files and 4,864 corpus files byte for byte | Publication is reproducible at full scale for the GPU profile |

Against the hybrid CPU run on the same scan, MinerU produced 42 structure conflicts instead of
699 and 5,785 resolved references instead of 2,945. Its figure assets fell from 3,805 to 700,
with 534 captioned instead of 379. The hybrid profile is a CPU route for born-digital and mixed
PDFs, and MinerU stays the provisional profile for this scan. Accuracy for either still needs
the accepted reference. A stage repeated on resume, a republished byte that differs, or a page
read without the GPU would overturn this evidence.

### Second pre-release pass: hybrid stage version 5

The owner asked on 2026-11-29 to run the audit again after `book-hybrid-scan-visual-precision`
landed. That task is the only production change since the first pass. It bumped the hybrid stage
to version 5 and routed text-like scan ink to empty `unknown` blocks. Its record checked the vault
and queue, but not the corpus, resume, or repeat publication of a version 5 run.

| Seam | Verdict | Pinned by |
| --- | --- | --- |
| Cache-key completeness | Pinned. The version bump invalidates every version 4 hybrid record. `scan_sheet` reads only the source page, which the key already digests, and the thresholds are code | `test_a_cache_key_change_reruns_only_the_affected_stage` |
| Coordinate frame | Pinned. An unread box keeps the render-pixel frame of the candidate it replaced | `test_scanned_index_routes_text_and_edge_ink_to_review` |
| Id stability under a repeat run | **Unpinned before this pass.** Now pinned | `test_a_repeat_scan_run_keeps_unread_block_ids_and_readings` (new) |
| Export-contract boundary: unread scan regions in the corpus | **Unpinned before this pass.** Now pinned. An omission in the vault and queue must also be a marker token and a citation-sidecar marker for a corpus reader | `test_every_unread_scan_region_is_a_corpus_marker` (new) |

No new finding: both seams held on the current tree. Each new test was shown once to fail with its
seam broken on purpose:

| Test | Failure with the seam broken |
| --- | --- |
| `test_every_unread_scan_region_is_a_corpus_marker` | With projection skipping `unknown` units, `assert {'p0001-b0001', ...} <= set()`: no unread region reached the corpus |
| `test_a_repeat_scan_run_keeps_unread_block_ids_and_readings` | With `split_scan_ink` shuffling its unread boxes, the `hybrid/ocr/reading.json` digests differed three times out of three |

On 2026-11-29 the same ASUS V16 V3607VH, on its Intel Core 5 210H CPU only, took the version 5
whole-book run accepted in record 0038 through projection, resume, and repeat publication. The
host's RTX 5050 Laptop GPU stayed idle, because no stage of the hybrid profile uses it. The run
uses PyMuPDF 1.28.2, OpenCV 5.1.0, and Tesseract 5.5.0 with the English data of record 0038.

| Check | Result | Reading |
| --- | --- | --- |
| Corpus | `make book-ocr-project BOOK_LICENCE=local-only`: 131 s, 846 MB peak RSS. 1,659 documents, all `local-only`, no revisions. Citation sidecars cover all 1,067 PDF pages and 8,340,290 characters in 2,335 page rows | Every page is cited at version 5 |
| Markers | 73,387 corpus marker tokens: 63,714 low-confidence and 9,673 empty. The queue has 73,946 entries, and the 559 without a corpus marker are 555 low-confidence readings on running headers and 4 on folios | Every unread region the version 5 route added reaches the corpus. Every unprojected marker is furniture, as at version 4 |
| Cache-only resume | `make book-ocr BOOK_RESUME=<run>` cached all 4,268 stages in 172 s, with all 4,268 `stage.json` digests unchanged. The run's `reuse_from` directory had been deleted, and the dry run and resume both passed | Resume needs nothing outside the run once its stages are committed |
| Interrupted re-render | A power loss during `make book-ocr-render` left a staging `.partial` tree of 57,886 files beside the vault. All 152,246 published vault, metadata, and review files kept their digests. The next render removed the `.partial` before staging | An interrupted publication leaves the last published vault intact |
| Repeat publication | The re-render took 315 s with validation, and its 1,660 content files and 1,612 figure assets reproduced all 152,246 files and the source link byte for byte. The re-projection took 70 s and reproduced all 6,636 corpus files byte for byte. Validation reported zero findings and the four warnings of record 0038 | Publication after resume and after an interruption is reproducible at version 5 |
| Kill and resume on a fresh run | A new run of PDF pages 345-354, 630-635, and 995-1034 was `SIGKILL`ed after 42 s, with 45 stages committed and one partial. Resume discarded the partial, cached the 45 with their digests unchanged, and ran the other 179 in 64 s. On all 56 pages the five hybrid readings, `blocks.json`, and `resolved.json` match the whole-book run byte for byte | Version 5 is deterministic across independent runs and resume, including the labelled graph, the curved table, and the index pages |

This is publication, resume, and determinism evidence for the version 5 hybrid route. It measures
no accuracy, because no reference has been accepted. A queue entry off the furniture without a
corpus marker, a republished byte that differs, or a resumed stage that changes its record would
overturn it.

## Acceptance evidence

Status: closed on 2026-11-29 at the owner's request, after both pre-release passes. The one gate
left open -- folding in the limitations the release gates find -- moves unchanged to
`stage-1-implementation-audit`, which audits Stage 1 as a whole: this capability and
`pdf-source-ontology`. This record is that audit's baseline for `scanned-book-recovery`.

| Gate | Result |
| --- | --- |
| `make ci` | Passed on 2026-11-29: format, lint, mypy over 346 source files, complexity, shell lint, documentation links, spec-plan integrity, the closed-research register, 19 schema families with no drift, and 532 tests, including the GPU tests of record 0037. Passed again on 2026-11-29 after the second pass: mypy over 348 source files and 535 tests |
| `make lint-md` | Passed |
| Seam tests shown failing | The four regression tests above failed with their fix reverted and passed with it. The two second-pass tests failed with their seam broken on purpose and passed on the tree |
| Wheel smoke | `tests/wheel_smoke.py` passed in a fresh Python 3.12 venv outside the checkout with the wheel built from this tree: 11 pages interrupted and resumed, a valid vault, five documents with three markers, and zero revisions on repeat projection. The CLI passed dry run, a six-page run with one planted failure, and resume with 11 cached stage results |
| Property map | Every property and registry clause names its tests or the human gate it waits on |
| Findings | Three fixed. The visual-precision limitation was routed to `book-hybrid-scan-visual-precision` and accepted in record 0038. The second pass found no defect and pinned two seams. The real-run limitations, including the two that version 5 left, are dispositioned above |

## Handoff

- The first pass left the task in the plan with `Requires: book-ocr-first-release`, to fold in
  the limitations `book-review-queue-resolution`, `book-vault-obsidian-acceptance`, and
  `book-ocr-first-release` find, against this map.
- The new optional task `book-hybrid-scan-visual-precision` owns the figure false positives.
- In the same change the plan gained the knowledge-graph tasks under `pdf-source-ontology` and
  the new `kn-event-horizon-integration` capability. The plan went from 7 tasks (3 agent, 4
  human) to 18 (12 agent, 6 human). The registry gained row 6, `kn-event-horizon-integration`,
  and the `pdf-source-ontology` evaluation gained the knowledge-graph clauses.
- The second pass, on 2026-11-29, changed no production code and no plan task. The plan still
  held 17 tasks (11 agent, 6 human) after it.
- On 2026-11-29 the owner closed this task and replaced the per-capability closing audits with one
  per stage. The plan removed this task and its now-empty agent-lane group, and gained
  `stage-1-implementation-audit` (serving `pdf-source-ontology`, requiring
  `book-ocr-first-release` and `book-ontology-vault-review`), `stage-2-implementation-audit`
  (requiring `book-contract-namespace`), and `stage-3-implementation-audit` (requiring
  `book-kn-consumer-acceptance`), all optional. The plan went from 17 tasks (11 agent, 6 human)
  to 19 (13 agent, 6 human). The release-gate input this task waited on is now Stage 1 audit
  input, measured against the property-to-test map above.
- `scanned-book-recovery` remains `planned` pending its release gates.
