## Scanned-book recovery: the resumable per-page, per-stage `book-ocr` run.

.PHONY: quick-start book-ocr book-ocr-status book-ocr-engines book-ocr-score book-ocr-compare \
	book-ocr-pilot-select book-ocr-pilot-run \
	book-ocr-review-queue book-ocr-review-queue-open book-ocr-structure book-ocr-identify book-ocr-render \
	book-ocr-ontology book-ocr-knowledge-graph book-ocr-term-candidates book-ocr-align-taxonomy book-ocr-project book-ocr-validate \
	book-ocr-corpus-graph book-ocr-validate-corpus book-ocr-package book-ocr-validate-package \
	book-survey-list book-survey-install book-survey-smoke book-survey-rescore book-pdf-evaluate

# GNU Make treats a positional PDF as a second goal. Only consume PDF goals for quick-start.
ifneq ($(filter quick-start,$(MAKECMDGOALS)),)
quick_start_pdf := $(filter %.pdf %.PDF,$(MAKECMDGOALS))
ifneq ($(quick_start_pdf),)
.PHONY: $(quick_start_pdf)
$(quick_start_pdf): quick-start
	@:
endif
endif

quick-start: ## Recover, review, and publish a PDF (make quick-start /path/to/book.pdf)
	@bash "$(PROJECT_ROOT)/scripts/quick-start/qs.sh" $(foreach pdf,$(quick_start_pdf),'$(subst ','"'"',$(pdf))')

book-ocr: ## Run (or BOOK_DRY_RUN=1 validate) a scanned-book recovery over BOOK_PDF (BOOK_PAGES=1-, BOOK_BATCH_PAGES=25, BOOK_STAGES=render, BOOK_CONFIG=yaml, BOOK_SOURCE_POLICY=symlink|copy|reference, BOOK_REUSE_FROM=run, BOOK_OUT_DIR=); BOOK_RESUME=<run-dir> continues a run
	@test -x "$(VENV)/bin/book-ocr" || { echo "ERROR: .venv missing -- run 'make bootstrap' first"; exit 1; }
	@args=(); \
	if [ -n "$(BOOK_PDF)" ]; then args+=("$(BOOK_PDF)"); fi; \
	if [ -n "$(BOOK_RESUME)" ]; then args+=(--resume "$(BOOK_RESUME)"); fi; \
	if [ -n "$(BOOK_PAGES)" ]; then args+=(--pages "$(BOOK_PAGES)"); fi; \
	if [ -n "$(BOOK_BATCH_PAGES)" ]; then args+=(--batch-pages "$(BOOK_BATCH_PAGES)"); fi; \
	if [ -n "$(BOOK_MAX_ATTEMPTS)" ]; then args+=(--max-attempts "$(BOOK_MAX_ATTEMPTS)"); fi; \
	if [ -n "$(BOOK_STAGES)" ]; then args+=(--stages "$(BOOK_STAGES)"); fi; \
	if [ -n "$(BOOK_CONFIG)" ]; then args+=(--config "$(BOOK_CONFIG)"); fi; \
	if [ -n "$(BOOK_SOURCE_POLICY)" ]; then args+=(--source-policy "$(BOOK_SOURCE_POLICY)"); fi; \
	if [ -n "$(BOOK_REUSE_FROM)" ]; then args+=(--reuse-from "$(BOOK_REUSE_FROM)"); fi; \
	if [ -n "$(BOOK_OUT_DIR)" ]; then args+=(--out-dir "$(BOOK_OUT_DIR)"); fi; \
	if [ -n "$(BOOK_DRY_RUN)" ]; then args+=(--dry-run); fi; \
	$(BOOK_OCR) run "$${args[@]}"

book-ocr-status: ## Report per-page, per-stage status of BOOK_RUN (BOOK_SHOW=all|open|none, BOOK_JSON=1 prints the page manifest)
	@test -x "$(VENV)/bin/book-ocr" || { echo "ERROR: .venv missing -- run 'make bootstrap' first"; exit 1; }
	@args=("$(BOOK_RUN)" --show "$(or $(BOOK_SHOW),all)"); \
	if [ -n "$(BOOK_JSON)" ]; then args+=(--json); fi; \
	$(BOOK_OCR) status "$${args[@]}"

book-ocr-score: ## Score BOOK_RUN against reference dir BOOK_REFERENCE (BOOK_ACCEPTANCE=, BOOK_CITATIONS=, BOOK_ENGINE=, BOOK_SCORE_OUT=, BOOK_JSON=1)
	@test -x "$(VENV)/bin/book-ocr" || { echo "ERROR: .venv missing -- run 'make bootstrap' first"; exit 1; }
	@test -n "$(BOOK_REFERENCE)" || { echo "ERROR: set BOOK_REFERENCE=<reference-dir>"; exit 2; }
	@args=(--reference "$(BOOK_REFERENCE)"); \
	if [ -n "$(BOOK_RUN)" ]; then args+=("$(BOOK_RUN)"); fi; \
	if [ -n "$(BOOK_CITATIONS)" ]; then args+=(--citations "$(BOOK_CITATIONS)"); fi; \
	if [ -n "$(BOOK_ACCEPTANCE)" ]; then args+=(--acceptance "$(BOOK_ACCEPTANCE)"); fi; \
	if [ -n "$(BOOK_ENGINE)" ]; then args+=(--engine "$(BOOK_ENGINE)"); fi; \
	if [ -n "$(BOOK_SCORE_OUT)" ]; then args+=(--out "$(BOOK_SCORE_OUT)"); fi; \
	if [ -n "$(BOOK_JSON)" ]; then args+=(--json); fi; \
	$(BOOK_OCR) score "$${args[@]}"

book-ocr-compare: ## Compare accepted pilot lanes in BOOK_MANIFEST (BOOK_COMPARE_OUT=, BOOK_COMPARE_CONFIG=)
	@test -x "$(VENV)/bin/book-ocr" || { echo "ERROR: .venv missing -- run 'make bootstrap' first"; exit 1; }
	@test -n "$(BOOK_MANIFEST)" || { echo "ERROR: set BOOK_MANIFEST=<comparison-manifest>"; exit 2; }
	@test -n "$(BOOK_COMPARE_OUT)" || { echo "ERROR: set BOOK_COMPARE_OUT=<report.json>"; exit 2; }
	@test -n "$(BOOK_COMPARE_CONFIG)" || { echo "ERROR: set BOOK_COMPARE_CONFIG=<book-ocr.yaml>"; exit 2; }
	@$(BOOK_OCR) compare "$(BOOK_MANIFEST)" \
		--out "$(BOOK_COMPARE_OUT)" --config-out "$(BOOK_COMPARE_CONFIG)"

book-ocr-pilot-run: ## Run the pilot roster one engine at a time (BOOK_PDF=, BOOK_PILOT=, BOOK_REUSE_FROM=, BOOK_LANGUAGE=eng, BOOK_DRY_RUN=1, BOOK_RESUME=)
	@test -x "$(VENV)/bin/book-ocr" || { echo "ERROR: .venv missing -- run 'make bootstrap' first"; exit 1; }
	@args=(); \
	if [ -n "$(BOOK_PDF)" ]; then args+=("$(BOOK_PDF)"); fi; \
	if [ -n "$(BOOK_PILOT)" ]; then args+=(--pilot "$(BOOK_PILOT)"); fi; \
	if [ -n "$(BOOK_REUSE_FROM)" ]; then args+=(--reuse-from "$(BOOK_REUSE_FROM)"); fi; \
	if [ -n "$(BOOK_LANGUAGE)" ]; then args+=(--language "$(BOOK_LANGUAGE)"); fi; \
	if [ -n "$(BOOK_OUT_DIR)" ]; then args+=(--out-root "$(BOOK_OUT_DIR)"); fi; \
	if [ -n "$(BOOK_RESUME)" ]; then args+=(--resume "$(BOOK_RESUME)"); fi; \
	if [ -n "$(BOOK_DRY_RUN)" ]; then args+=(--dry-run); fi; \
	if [ -n "$(BOOK_REFERENCE)" ]; then args+=(--reference "$(BOOK_REFERENCE)"); fi; \
	if [ -n "$(BOOK_PREDRAFT)" ]; then args+=(--predraft "$(BOOK_PREDRAFT)"); fi; \
	if [ -n "$(BOOK_ACCEPTS)" ]; then args+=(--accepts "$(BOOK_ACCEPTS)"); fi; \
	if [ -n "$(BOOK_MANIFEST)" ]; then args+=(--manifest-out "$(BOOK_MANIFEST)"); fi; \
	$(BOOK_OCR) pilot-run "$${args[@]}"

book-ocr-pilot-select: ## Select a seeded pilot from BOOK_RUN (BOOK_PILOT_SIZE=25, BOOK_PILOT_SEED=0, BOOK_PILOT_FROZEN=, BOOK_PILOT_OUT=)
	@test -x "$(VENV)/bin/book-ocr" || { echo "ERROR: .venv missing -- run 'make bootstrap' first"; exit 1; }
	@test -n "$(BOOK_RUN)" || { echo "ERROR: set BOOK_RUN=<run-dir>"; exit 2; }
	@args=("$(BOOK_RUN)" --size "$(or $(BOOK_PILOT_SIZE),25)" --seed "$(or $(BOOK_PILOT_SEED),0)"); \
	if [ -n "$(BOOK_PILOT_FROZEN)" ]; then args+=(--frozen "$(BOOK_PILOT_FROZEN)"); fi; \
	if [ -n "$(BOOK_PILOT_OUT)" ]; then args+=(--out "$(BOOK_PILOT_OUT)"); fi; \
	$(BOOK_OCR) pilot-select "$${args[@]}"

book-ocr-review-queue: ## Write uncertainty markers, crops, the quality manifest, and the review queue for BOOK_RUN
	@test -x "$(VENV)/bin/book-ocr" || { echo "ERROR: .venv missing -- run 'make bootstrap' first"; exit 1; }
	@test -n "$(BOOK_RUN)" || { echo "ERROR: set BOOK_RUN=<run-dir>"; exit 2; }
	@$(BOOK_OCR) review-queue build "$(BOOK_RUN)"

book-ocr-review-queue-open: ## Open the local worksheet for BOOK_RUN (BOOK_QUEUE_SAMPLE=, BOOK_QUEUE_TAXONOMY=1, BOOK_QUEUE_PORT=8766)
	@test -x "$(VENV)/bin/book-ocr" || { echo "ERROR: .venv missing -- run 'make bootstrap' first"; exit 1; }
	@test -n "$(BOOK_RUN)" || { echo "ERROR: set BOOK_RUN=<run-dir>"; exit 2; }
	@args=("$(BOOK_RUN)" --port "$(or $(BOOK_QUEUE_PORT),8766)"); \
	if [ -n "$(BOOK_QUEUE_SAMPLE)" ]; then args+=(--sample "$(BOOK_QUEUE_SAMPLE)"); fi; \
	if [ -n "$(BOOK_QUEUE_TAXONOMY)" ]; then args+=(--taxonomy); fi; \
	$(BOOK_OCR) review-queue open "$${args[@]}"

book-ocr-structure: ## Infer printed pages, hierarchy, and numbering inventory for BOOK_RUN
	@test -x "$(VENV)/bin/book-ocr" || { echo "ERROR: .venv missing -- run 'make bootstrap' first"; exit 1; }
	@test -n "$(BOOK_RUN)" || { echo "ERROR: set BOOK_RUN=<run-dir>"; exit 2; }
	@$(BOOK_OCR) structure "$(BOOK_RUN)"

book-ocr-identify: ## Identify BOOK_RUN and print its citation (BOOK_LANGUAGE=)
	@test -x "$(VENV)/bin/book-ocr" || { echo "ERROR: .venv missing -- run 'make bootstrap' first"; exit 1; }
	@test -n "$(BOOK_RUN)" || { echo "ERROR: set BOOK_RUN=<run-dir>"; exit 2; }
	@args=("$(BOOK_RUN)"); \
	if [ -n "$(BOOK_LANGUAGE)" ]; then args+=(--language "$(BOOK_LANGUAGE)"); fi; \
	$(BOOK_OCR) identify "$${args[@]}"

book-ocr-render: ## Render BOOK_RUN as an Obsidian vault (BOOK_OUTPUT=, BOOK_SOURCE_POLICY=symlink|copy|reference, BOOK_PAGE_FALLBACK=1, BOOK_SECTION_CAP=, BOOK_SLUG=, BOOK_REFERENCE_GRAMMAR=, BOOK_CANDIDATE_CONFIG=, BOOK_ONTOLOGY_PROFILE=)
	@test -x "$(VENV)/bin/book-ocr" || { echo "ERROR: .venv missing -- run 'make bootstrap' first"; exit 1; }
	@test -n "$(BOOK_RUN)" || { echo "ERROR: set BOOK_RUN=<run-dir>"; exit 2; }
	@args=("$(BOOK_RUN)" --source-policy "$(or $(BOOK_SOURCE_POLICY),symlink)"); \
	if [ -n "$(BOOK_OUTPUT)" ]; then args+=(--output "$(BOOK_OUTPUT)"); fi; \
	if [ -n "$(BOOK_PAGE_FALLBACK)" ]; then args+=(--page-fallback); fi; \
	if [ -n "$(BOOK_SECTION_CAP)" ]; then args+=(--section-cap "$(BOOK_SECTION_CAP)"); fi; \
	if [ -n "$(BOOK_SLUG)" ]; then args+=(--slug "$(BOOK_SLUG)"); fi; \
	if [ -n "$(BOOK_REFERENCE_GRAMMAR)" ]; then args+=(--reference-grammar "$(BOOK_REFERENCE_GRAMMAR)"); fi; \
	if [ -n "$(BOOK_CANDIDATE_CONFIG)" ]; then args+=(--candidate-config "$(BOOK_CANDIDATE_CONFIG)"); fi; \
	if [ -n "$(BOOK_ONTOLOGY_PROFILE)" ]; then args+=(--ontology-profile "$(BOOK_ONTOLOGY_PROFILE)"); fi; \
	$(BOOK_OCR) render "$${args[@]}"

book-ocr-ontology: ## Publish the source-grounded ontology of BOOK_RUN (BOOK_ONTOLOGY= output file, BOOK_SECTION_CAP=, BOOK_SLUG=, BOOK_REFERENCE_GRAMMAR=)
	@test -x "$(VENV)/bin/book-ocr" || { echo "ERROR: .venv missing -- run 'make bootstrap' first"; exit 1; }
	@test -n "$(BOOK_RUN)" || { echo "ERROR: set BOOK_RUN=<run-dir>"; exit 2; }
	@args=("$(BOOK_RUN)"); \
	if [ -n "$(BOOK_ONTOLOGY)" ]; then args+=(--out "$(BOOK_ONTOLOGY)"); fi; \
	if [ -n "$(BOOK_SECTION_CAP)" ]; then args+=(--section-cap "$(BOOK_SECTION_CAP)"); fi; \
	if [ -n "$(BOOK_SLUG)" ]; then args+=(--slug "$(BOOK_SLUG)"); fi; \
	if [ -n "$(BOOK_REFERENCE_GRAMMAR)" ]; then args+=(--reference-grammar "$(BOOK_REFERENCE_GRAMMAR)"); fi; \
	$(BOOK_OCR) ontology "$${args[@]}"

book-ocr-knowledge-graph: ## Publish the graph and SKOS of BOOK_RUN (BOOK_GRAPH_DIR=, BOOK_LANGUAGE=, BOOK_SECTION_CAP=, BOOK_SLUG=, BOOK_REFERENCE_GRAMMAR=, BOOK_CANDIDATE_CONFIG=)
	@test -x "$(VENV)/bin/book-ocr" || { echo "ERROR: .venv missing -- run 'make bootstrap' first"; exit 1; }
	@test -n "$(BOOK_RUN)" || { echo "ERROR: set BOOK_RUN=<run-dir>"; exit 2; }
	@args=("$(BOOK_RUN)"); \
	if [ -n "$(BOOK_GRAPH_DIR)" ]; then args+=(--out "$(BOOK_GRAPH_DIR)"); fi; \
	if [ -n "$(BOOK_LANGUAGE)" ]; then args+=(--language "$(BOOK_LANGUAGE)"); fi; \
	if [ -n "$(BOOK_SECTION_CAP)" ]; then args+=(--section-cap "$(BOOK_SECTION_CAP)"); fi; \
	if [ -n "$(BOOK_SLUG)" ]; then args+=(--slug "$(BOOK_SLUG)"); fi; \
	if [ -n "$(BOOK_REFERENCE_GRAMMAR)" ]; then args+=(--reference-grammar "$(BOOK_REFERENCE_GRAMMAR)"); fi; \
	if [ -n "$(BOOK_CANDIDATE_CONFIG)" ]; then args+=(--candidate-config "$(BOOK_CANDIDATE_CONFIG)"); fi; \
	$(BOOK_OCR) knowledge-graph "$${args[@]}"

book-ocr-corpus-graph: ## Build a corpus from BOOK_VAULT and BOOK_OTHER_VAULT (BOOK_OUTPUT=, BOOK_CORPUS_DECISIONS=)
	@test -x "$(VENV)/bin/book-ocr" || { echo "ERROR: .venv missing -- run 'make bootstrap' first"; exit 1; }
	@test -n "$(BOOK_VAULT)" -a -n "$(BOOK_OTHER_VAULT)" || { echo "ERROR: set BOOK_VAULT and BOOK_OTHER_VAULT"; exit 2; }
	@args=("$(BOOK_VAULT)" "$(BOOK_OTHER_VAULT)"); \
	if [ -n "$(BOOK_OUTPUT)" ]; then args+=(--out "$(BOOK_OUTPUT)"); fi; \
	if [ -n "$(BOOK_CORPUS_DECISIONS)" ]; then args+=(--decisions "$(BOOK_CORPUS_DECISIONS)"); fi; \
	$(BOOK_OCR) corpus-graph "$${args[@]}"

book-ocr-validate-corpus: ## Check a corpus vault at BOOK_DIR without rewriting it
	@test -x "$(VENV)/bin/book-ocr" || { echo "ERROR: .venv missing -- run 'make bootstrap' first"; exit 1; }
	@test -n "$(BOOK_DIR)" || { echo "ERROR: set BOOK_DIR=<corpus-vault>"; exit 2; }
	@$(BOOK_OCR) validate-corpus "$(BOOK_DIR)"

book-ocr-term-candidates: ## Publish term proposals for BOOK_RUN (BOOK_TERM_CANDIDATES= output file, BOOK_CANDIDATE_CONFIG=, BOOK_SECTION_CAP=, BOOK_SLUG=, BOOK_REFERENCE_GRAMMAR=)
	@test -x "$(VENV)/bin/book-ocr" || { echo "ERROR: .venv missing -- run 'make bootstrap' first"; exit 1; }
	@test -n "$(BOOK_RUN)" || { echo "ERROR: set BOOK_RUN=<run-dir>"; exit 2; }
	@args=("$(BOOK_RUN)"); \
	if [ -n "$(BOOK_TERM_CANDIDATES)" ]; then args+=(--out "$(BOOK_TERM_CANDIDATES)"); fi; \
	if [ -n "$(BOOK_CANDIDATE_CONFIG)" ]; then args+=(--candidate-config "$(BOOK_CANDIDATE_CONFIG)"); fi; \
	if [ -n "$(BOOK_SECTION_CAP)" ]; then args+=(--section-cap "$(BOOK_SECTION_CAP)"); fi; \
	if [ -n "$(BOOK_SLUG)" ]; then args+=(--slug "$(BOOK_SLUG)"); fi; \
	if [ -n "$(BOOK_REFERENCE_GRAMMAR)" ]; then args+=(--reference-grammar "$(BOOK_REFERENCE_GRAMMAR)"); fi; \
	$(BOOK_OCR) term-candidates "$${args[@]}"

book-ocr-align-taxonomy: ## Align BOOK_RUN with BOOK_TAXONOMY=<scheme manifest> or reuse its pinned schemes
	@test -x "$(VENV)/bin/book-ocr" || { echo "ERROR: .venv missing -- run 'make bootstrap' first"; exit 1; }
	@test -n "$(BOOK_RUN)" || { echo "ERROR: set BOOK_RUN=<run-dir>"; exit 2; }
	@args=("$(BOOK_RUN)"); \
	if [ -n "$(BOOK_TAXONOMY)" ]; then args+=(--scheme "$(BOOK_TAXONOMY)"); fi; \
	$(BOOK_OCR) align-taxonomy "$${args[@]}"

book-ocr-project: ## Project BOOK_RUN into a retrieval corpus at BOOK_CORPUS (BOOK_LICENCE=redistributable|local-only required, BOOK_LANGUAGE=, BOOK_SECTION_CAP=, BOOK_SLUG=, BOOK_REFERENCE_GRAMMAR=)
	@test -x "$(VENV)/bin/book-ocr" || { echo "ERROR: .venv missing -- run 'make bootstrap' first"; exit 1; }
	@test -n "$(BOOK_RUN)" || { echo "ERROR: set BOOK_RUN=<run-dir>"; exit 2; }
	@test -n "$(BOOK_CORPUS)" || { echo "ERROR: set BOOK_CORPUS=<corpus-dir>"; exit 2; }
	@test -n "$(BOOK_LICENCE)" || { echo "ERROR: set BOOK_LICENCE=redistributable|local-only"; exit 2; }
	@args=("$(BOOK_RUN)" --out "$(BOOK_CORPUS)" --licence "$(BOOK_LICENCE)"); \
	if [ -n "$(BOOK_LANGUAGE)" ]; then args+=(--language "$(BOOK_LANGUAGE)"); fi; \
	if [ -n "$(BOOK_SECTION_CAP)" ]; then args+=(--section-cap "$(BOOK_SECTION_CAP)"); fi; \
	if [ -n "$(BOOK_SLUG)" ]; then args+=(--slug "$(BOOK_SLUG)"); fi; \
	if [ -n "$(BOOK_REFERENCE_GRAMMAR)" ]; then args+=(--reference-grammar "$(BOOK_REFERENCE_GRAMMAR)"); fi; \
	$(BOOK_OCR) project "$${args[@]}"

book-ocr-package: ## Package BOOK_RUN for a consumer at BOOK_PACKAGE (default DATA_DIR/book-ocr/packages/<run>.zip; BOOK_LICENCE=redistributable|local-only required, BOOK_LANGUAGE=, BOOK_SECTION_CAP=, BOOK_SLUG=, BOOK_REFERENCE_GRAMMAR=, BOOK_CANDIDATE_CONFIG=)
	@test -x "$(VENV)/bin/book-ocr" || { echo "ERROR: .venv missing -- run 'make bootstrap' first"; exit 1; }
	@test -n "$(BOOK_RUN)" || { echo "ERROR: set BOOK_RUN=<run-dir>"; exit 2; }
	@test -n "$(BOOK_LICENCE)" || { echo "ERROR: set BOOK_LICENCE=redistributable|local-only"; exit 2; }
	@out="$(or $(BOOK_PACKAGE),$(DATA_ROOT)/book-ocr/packages/$(notdir $(patsubst %/,%,$(BOOK_RUN))).zip)"; \
	mkdir -p "$$(dirname "$$out")"; \
	args=("$(BOOK_RUN)" --out "$$out" --licence "$(BOOK_LICENCE)"); \
	if [ -n "$(BOOK_LANGUAGE)" ]; then args+=(--language "$(BOOK_LANGUAGE)"); fi; \
	if [ -n "$(BOOK_SECTION_CAP)" ]; then args+=(--section-cap "$(BOOK_SECTION_CAP)"); fi; \
	if [ -n "$(BOOK_SLUG)" ]; then args+=(--slug "$(BOOK_SLUG)"); fi; \
	if [ -n "$(BOOK_REFERENCE_GRAMMAR)" ]; then args+=(--reference-grammar "$(BOOK_REFERENCE_GRAMMAR)"); fi; \
	if [ -n "$(BOOK_CANDIDATE_CONFIG)" ]; then args+=(--candidate-config "$(BOOK_CANDIDATE_CONFIG)"); fi; \
	$(BOOK_OCR) package "$${args[@]}"

book-ocr-validate-package: ## Verify the knowledge package at BOOK_PACKAGE against its manifest, contracts, and class
	@test -x "$(VENV)/bin/book-ocr" || { echo "ERROR: .venv missing -- run 'make bootstrap' first"; exit 1; }
	@test -n "$(BOOK_PACKAGE)" || { echo "ERROR: set BOOK_PACKAGE=<package-dir-or-zip>"; exit 2; }
	@$(BOOK_OCR) validate-package "$(BOOK_PACKAGE)"

book-ocr-validate: ## Validate a rendered vault at BOOK_DIR and write its processing report (BOOK_RUN= when the vault is outside the run)
	@test -x "$(VENV)/bin/book-ocr" || { echo "ERROR: .venv missing -- run 'make bootstrap' first"; exit 1; }
	@test -n "$(BOOK_DIR)" || { echo "ERROR: set BOOK_DIR=<book-dir>"; exit 2; }
	@args=("$(BOOK_DIR)"); \
	if [ -n "$(BOOK_RUN)" ]; then args+=(--run "$(BOOK_RUN)"); fi; \
	$(BOOK_OCR) validate "$${args[@]}"

book-ocr-engines: ## List ledger engines and whether each one can run on this host
	@test -x "$(VENV)/bin/book-ocr" || { echo "ERROR: .venv missing -- run 'make bootstrap' first"; exit 1; }
	@$(BOOK_OCR) engines

# The recovery-tool survey. Each candidate stack lives in its own uv virtualenv under
# $DATA_DIR/venvs/book-<env>/ (never .venv), and the install's uv cache defaults to
# $DATA_DIR/cache/uv so tens of GB of CUDA wheels land on the data volume, not the home directory.
# MAX_JOBS caps any source build a candidate triggers (AGENTS.md: bocr_max_jobs).
book-survey-list: ## List the surveyed recovery-tool candidates per stage (BOOK_SURVEY_STAGE=ocr|formula|...)
	@test -x "$(VENV)/bin/book-ocr" || { echo "ERROR: .venv missing -- run 'make bootstrap' first"; exit 1; }
	@$(BOOK_OCR) survey list $(if $(BOOK_SURVEY_STAGE),--stage "$(BOOK_SURVEY_STAGE)",)

book-survey-install: ## Install isolated survey environments under DATA_DIR/venvs/book-<env> (BOOK_SURVEY_ENVS=all|env,env)
	@test -x "$(VENV)/bin/book-ocr" || { echo "ERROR: .venv missing -- run 'make bootstrap' first"; exit 1; }
	@bash -c 'export UV_CACHE_DIR="$${UV_CACHE_DIR:-$(DATA_ROOT)/cache/uv}"; \
		source "$(PROJECT_ROOT)/scripts/shared/common.sh"; bocr_load_env; \
		MAX_JOBS="$$(bocr_max_jobs)" CMAKE_BUILD_PARALLEL_LEVEL="$$(bocr_max_jobs)" \
		"$(VENV)/bin/book-ocr" survey install --envs "$(or $(BOOK_SURVEY_ENVS),all)"'

book-survey-smoke: ## One-page smoke of each candidate, one at a time (BOOK_SURVEY_CANDIDATES=all|ids, BOOK_SURVEY_PAGES="synthetic <pdf>:<page>")
	@test -x "$(VENV)/bin/book-ocr" || { echo "ERROR: .venv missing -- run 'make bootstrap' first"; exit 1; }
	@args=(--candidates "$(or $(BOOK_SURVEY_CANDIDATES),all)"); \
	for p in $(or $(BOOK_SURVEY_PAGES),synthetic); do args+=(--page "$$p"); done; \
	$(BOOK_OCR) survey smoke "$${args[@]}"

book-survey-rescore: ## Recompute a survey's synthetic-page smoke scores from its saved readings, no GPU (BOOK_SURVEY_DIR=<run-dir>/survey)
	@test -x "$(VENV)/bin/book-ocr" || { echo "ERROR: .venv missing -- run 'make bootstrap' first"; exit 1; }
	@test -n "$(BOOK_SURVEY_DIR)" || { echo "ERROR: set BOOK_SURVEY_DIR=<run-dir>/survey"; exit 2; }
	@$(BOOK_OCR) survey rescore "$(BOOK_SURVEY_DIR)"

book-pdf-evaluate: ## Compare local PDF lanes (BOOK_PDF=, BOOK_PILOT=, BOOK_CONFIG=, BOOK_OUT_DIR=, BOOK_PDF_LANES=)
	@test -x "$(VENV)/bin/book-ocr" || { echo "ERROR: .venv missing -- run 'make bootstrap' first"; exit 1; }
	@test -n "$(BOOK_PDF)" -a -n "$(BOOK_PILOT)" -a -n "$(BOOK_CONFIG)" || \
		{ echo "ERROR: set BOOK_PDF, BOOK_PILOT and BOOK_CONFIG"; exit 2; }
	@args=("$(BOOK_PDF)" --pilot "$(BOOK_PILOT)" --profile "$(BOOK_CONFIG)"); \
	if [ -n "$(BOOK_OUT_DIR)" ]; then args+=(--out "$(BOOK_OUT_DIR)"); fi; \
	if [ -n "$(BOOK_PDF_LANES)" ]; then args+=(--lanes "$(BOOK_PDF_LANES)"); fi; \
	$(BOOK_OCR) survey pdf-evaluate "$${args[@]}"

.PHONY: book-ocr-pilot-prepare book-ocr-pilot-review book-ocr-pilot-review-status \
	book-ocr-pilot-finalize

book-ocr-pilot-prepare: ## Merge BOOK_PRIMARY and BOOK_ALTERNATE over BOOK_PILOT and BOOK_PDF (BOOK_REVIEW=, BOOK_ALTERNATE_OVERRIDE=, BOOK_PRIMARY_ENGINE=, BOOK_ALTERNATE_ENGINE=)
	@test -x "$(VENV)/bin/book-ocr" || { echo "ERROR: .venv missing -- run 'make bootstrap' first"; exit 1; }
	@$(BOOK_OCR) pilot-review prepare --source "$(BOOK_PDF)" \
		--pilot "$(BOOK_PILOT)" --primary "$(BOOK_PRIMARY)" --alternate "$(BOOK_ALTERNATE)" \
		$(if $(BOOK_REVIEW),--output "$(BOOK_REVIEW)") \
		$(if $(BOOK_ALTERNATE_OVERRIDE),--alternate-override "$(BOOK_ALTERNATE_OVERRIDE)") \
		$(if $(BOOK_PRIMARY_ENGINE),--primary-engine "$(BOOK_PRIMARY_ENGINE)") \
		$(if $(BOOK_ALTERNATE_ENGINE),--alternate-engine "$(BOOK_ALTERNATE_ENGINE)")

book-ocr-pilot-review: ## Open the local side-by-side worksheet for BOOK_REVIEW (BOOK_REVIEW_PORT=8765)
	@test -x "$(VENV)/bin/book-ocr" || { echo "ERROR: .venv missing -- run 'make bootstrap' first"; exit 1; }
	@test -n "$(BOOK_REVIEW)" || { echo "ERROR: set BOOK_REVIEW=<review-bundle>"; exit 2; }
	@$(BOOK_OCR) pilot-review open "$(BOOK_REVIEW)" \
		--port "$(or $(BOOK_REVIEW_PORT),8765)"

book-ocr-pilot-review-status: ## Report pending or accepted pages in BOOK_REVIEW
	@test -x "$(VENV)/bin/book-ocr" || { echo "ERROR: .venv missing -- run 'make bootstrap' first"; exit 1; }
	@test -n "$(BOOK_REVIEW)" || { echo "ERROR: set BOOK_REVIEW=<review-bundle>"; exit 2; }
	@$(BOOK_OCR) pilot-review status "$(BOOK_REVIEW)"

book-ocr-pilot-finalize: ## Export a reference and acceptance record from BOOK_REVIEW after all page accepts
	@test -x "$(VENV)/bin/book-ocr" || { echo "ERROR: .venv missing -- run 'make bootstrap' first"; exit 1; }
	@test -n "$(BOOK_REVIEW)" || { echo "ERROR: set BOOK_REVIEW=<review-bundle>"; exit 2; }
	@$(BOOK_OCR) pilot-review finalize "$(BOOK_REVIEW)"
