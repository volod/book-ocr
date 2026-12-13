# Scoring, pilot lanes and their review, and the recovery-tool survey.
##@ Evaluation and Survey

.PHONY: book-ocr-score book-ocr-compare book-ocr-pilot-select book-ocr-pilot-run \
	book-ocr-pilot-prepare book-ocr-pilot-review book-ocr-pilot-review-status \
	book-ocr-pilot-finalize book-survey-list book-survey-install book-survey-smoke \
	book-survey-rescore book-pdf-evaluate

book-ocr-score: ## Score BOOK_RUN against reference dir BOOK_REFERENCE (BOOK_ACCEPTANCE=, BOOK_CITATIONS=, BOOK_ENGINE=, BOOK_SCORE_OUT=, BOOK_JSON=1)
	@$(REQUIRE_BOOK_OCR)
	@$(call require_var,BOOK_REFERENCE,<reference-dir>)
	@args=(--reference "$(BOOK_REFERENCE)"); \
	if [ -n "$(BOOK_RUN)" ]; then args+=("$(BOOK_RUN)"); fi; \
	if [ -n "$(BOOK_CITATIONS)" ]; then args+=(--citations "$(BOOK_CITATIONS)"); fi; \
	if [ -n "$(BOOK_ACCEPTANCE)" ]; then args+=(--acceptance "$(BOOK_ACCEPTANCE)"); fi; \
	if [ -n "$(BOOK_ENGINE)" ]; then args+=(--engine "$(BOOK_ENGINE)"); fi; \
	if [ -n "$(BOOK_SCORE_OUT)" ]; then args+=(--out "$(BOOK_SCORE_OUT)"); fi; \
	if [ -n "$(BOOK_JSON)" ]; then args+=(--json); fi; \
	$(BOOK_OCR) score "$${args[@]}"

book-ocr-compare: ## Compare accepted pilot lanes in BOOK_MANIFEST (BOOK_COMPARE_OUT=, BOOK_COMPARE_CONFIG=)
	@$(REQUIRE_BOOK_OCR)
	@$(call require_var,BOOK_MANIFEST,<comparison-manifest>)
	@$(call require_var,BOOK_COMPARE_OUT,<report.json>)
	@$(call require_var,BOOK_COMPARE_CONFIG,<book-ocr.yaml>)
	@$(BOOK_OCR) compare "$(BOOK_MANIFEST)" \
		--out "$(BOOK_COMPARE_OUT)" --config-out "$(BOOK_COMPARE_CONFIG)"

book-ocr-pilot-select: ## Select a seeded pilot from BOOK_RUN (BOOK_PILOT_SIZE=25, BOOK_PILOT_SEED=0, BOOK_PILOT_FROZEN=, BOOK_PILOT_OUT=)
	@$(REQUIRE_BOOK_OCR)
	@$(call require_var,BOOK_RUN,<run-dir>)
	@args=("$(BOOK_RUN)" --size "$(or $(BOOK_PILOT_SIZE),25)" --seed "$(or $(BOOK_PILOT_SEED),0)"); \
	if [ -n "$(BOOK_PILOT_FROZEN)" ]; then args+=(--frozen "$(BOOK_PILOT_FROZEN)"); fi; \
	if [ -n "$(BOOK_PILOT_OUT)" ]; then args+=(--out "$(BOOK_PILOT_OUT)"); fi; \
	$(BOOK_OCR) pilot-select "$${args[@]}"

book-ocr-pilot-run: ## Run the pilot roster one engine at a time (BOOK_PDF=, BOOK_PILOT=, BOOK_REUSE_FROM=, BOOK_LANGUAGE=eng, BOOK_DRY_RUN=1, BOOK_RESUME=)
	@$(REQUIRE_BOOK_OCR)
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

book-ocr-pilot-prepare: ## Merge BOOK_PRIMARY and BOOK_ALTERNATE over BOOK_PILOT and BOOK_PDF (BOOK_REVIEW=, BOOK_ALTERNATE_OVERRIDE=, BOOK_PRIMARY_ENGINE=, BOOK_ALTERNATE_ENGINE=)
	@$(REQUIRE_BOOK_OCR)
	@$(BOOK_OCR) pilot-review prepare --source "$(BOOK_PDF)" \
		--pilot "$(BOOK_PILOT)" --primary "$(BOOK_PRIMARY)" --alternate "$(BOOK_ALTERNATE)" \
		$(if $(BOOK_REVIEW),--output "$(BOOK_REVIEW)") \
		$(if $(BOOK_ALTERNATE_OVERRIDE),--alternate-override "$(BOOK_ALTERNATE_OVERRIDE)") \
		$(if $(BOOK_PRIMARY_ENGINE),--primary-engine "$(BOOK_PRIMARY_ENGINE)") \
		$(if $(BOOK_ALTERNATE_ENGINE),--alternate-engine "$(BOOK_ALTERNATE_ENGINE)")

book-ocr-pilot-review: ## Open the local side-by-side worksheet for BOOK_REVIEW (BOOK_REVIEW_PORT=8765)
	@$(REQUIRE_BOOK_OCR)
	@$(call require_var,BOOK_REVIEW,<review-bundle>)
	@$(BOOK_OCR) pilot-review open "$(BOOK_REVIEW)" \
		--port "$(or $(BOOK_REVIEW_PORT),8765)"

book-ocr-pilot-review-status: ## Report pending or accepted pages in BOOK_REVIEW
	@$(REQUIRE_BOOK_OCR)
	@$(call require_var,BOOK_REVIEW,<review-bundle>)
	@$(BOOK_OCR) pilot-review status "$(BOOK_REVIEW)"

book-ocr-pilot-finalize: ## Export a reference and acceptance record from BOOK_REVIEW after all page accepts
	@$(REQUIRE_BOOK_OCR)
	@$(call require_var,BOOK_REVIEW,<review-bundle>)
	@$(BOOK_OCR) pilot-review finalize "$(BOOK_REVIEW)"

# The recovery-tool survey. Each candidate stack lives in its own uv virtualenv under
# $DATA_DIR/venvs/book-<env>/ (never .venv), and the install's uv cache defaults to
# $DATA_DIR/cache/uv so tens of GB of CUDA wheels land on the data volume, not the home directory.
# MAX_JOBS caps any source build a candidate triggers (AGENTS.md: bocr_max_jobs).
book-survey-list: ## List the surveyed recovery-tool candidates per stage (BOOK_SURVEY_STAGE=ocr|formula|...)
	@$(REQUIRE_BOOK_OCR)
	@$(BOOK_OCR) survey list $(if $(BOOK_SURVEY_STAGE),--stage "$(BOOK_SURVEY_STAGE)",)

book-survey-install: ## Install isolated survey environments under DATA_DIR/venvs/book-<env> (BOOK_SURVEY_ENVS=all|env,env)
	@$(REQUIRE_BOOK_OCR)
	@bash -c 'export UV_CACHE_DIR="$${UV_CACHE_DIR:-$(DATA_ROOT)/cache/uv}"; \
		source "$(PROJECT_ROOT)/scripts/shared/common.sh"; bocr_load_env; \
		MAX_JOBS="$$(bocr_max_jobs)" CMAKE_BUILD_PARALLEL_LEVEL="$$(bocr_max_jobs)" \
		"$(VENV)/bin/book-ocr" survey install --envs "$(or $(BOOK_SURVEY_ENVS),all)"'

book-survey-smoke: ## One-page smoke of each candidate, one at a time (BOOK_SURVEY_CANDIDATES=all|ids, BOOK_SURVEY_PAGES="synthetic <pdf>:<page>")
	@$(REQUIRE_BOOK_OCR)
	@args=(--candidates "$(or $(BOOK_SURVEY_CANDIDATES),all)"); \
	for p in $(or $(BOOK_SURVEY_PAGES),synthetic); do args+=(--page "$$p"); done; \
	$(BOOK_OCR) survey smoke "$${args[@]}"

book-survey-rescore: ## Recompute a survey's synthetic-page smoke scores from its saved readings, no GPU (BOOK_SURVEY_DIR=<run-dir>/survey)
	@$(REQUIRE_BOOK_OCR)
	@$(call require_var,BOOK_SURVEY_DIR,<run-dir>/survey)
	@$(BOOK_OCR) survey rescore "$(BOOK_SURVEY_DIR)"

book-pdf-evaluate: ## Compare local PDF lanes (BOOK_PDF=, BOOK_PILOT=, BOOK_CONFIG=, BOOK_OUT_DIR=, BOOK_PDF_LANES=)
	@$(REQUIRE_BOOK_OCR)
	@test -n "$(BOOK_PDF)" -a -n "$(BOOK_PILOT)" -a -n "$(BOOK_CONFIG)" || \
		{ echo "ERROR: set BOOK_PDF, BOOK_PILOT and BOOK_CONFIG"; exit 2; }
	@args=("$(BOOK_PDF)" --pilot "$(BOOK_PILOT)" --profile "$(BOOK_CONFIG)"); \
	if [ -n "$(BOOK_OUT_DIR)" ]; then args+=(--out "$(BOOK_OUT_DIR)"); fi; \
	if [ -n "$(BOOK_PDF_LANES)" ]; then args+=(--lanes "$(BOOK_PDF_LANES)"); fi; \
	$(BOOK_OCR) survey pdf-evaluate "$${args[@]}"
