# Recover a scanned PDF: the resumable per-page, per-stage run and the operator steps on it.
##@ Recovery

.PHONY: quick-start book-ocr book-ocr-status book-ocr-engines book-ocr-review-queue \
	book-ocr-review-queue-open book-ocr-structure book-ocr-identify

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
	@$(REQUIRE_BOOK_OCR)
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
	@$(REQUIRE_BOOK_OCR)
	@args=("$(BOOK_RUN)" --show "$(or $(BOOK_SHOW),all)"); \
	if [ -n "$(BOOK_JSON)" ]; then args+=(--json); fi; \
	$(BOOK_OCR) status "$${args[@]}"

book-ocr-engines: ## List ledger engines and whether each one can run on this host
	@$(REQUIRE_BOOK_OCR)
	@$(BOOK_OCR) engines

book-ocr-review-queue: ## Write uncertainty markers, crops, the quality manifest, and the review queue for BOOK_RUN
	@$(REQUIRE_BOOK_OCR)
	@$(call require_var,BOOK_RUN,<run-dir>)
	@$(BOOK_OCR) review-queue build "$(BOOK_RUN)"

book-ocr-review-queue-open: ## Open the local worksheet for BOOK_RUN (BOOK_QUEUE_SAMPLE=, BOOK_QUEUE_TAXONOMY=1, BOOK_QUEUE_PORT=8766)
	@$(REQUIRE_BOOK_OCR)
	@$(call require_var,BOOK_RUN,<run-dir>)
	@args=("$(BOOK_RUN)" --port "$(or $(BOOK_QUEUE_PORT),8766)"); \
	if [ -n "$(BOOK_QUEUE_SAMPLE)" ]; then args+=(--sample "$(BOOK_QUEUE_SAMPLE)"); fi; \
	if [ -n "$(BOOK_QUEUE_TAXONOMY)" ]; then args+=(--taxonomy); fi; \
	$(BOOK_OCR) review-queue open "$${args[@]}"

book-ocr-structure: ## Infer printed pages, hierarchy, and numbering inventory for BOOK_RUN
	@$(REQUIRE_BOOK_OCR)
	@$(call require_var,BOOK_RUN,<run-dir>)
	@$(BOOK_OCR) structure "$(BOOK_RUN)"

book-ocr-identify: ## Identify BOOK_RUN and print its citation (BOOK_LANGUAGE=)
	@$(REQUIRE_BOOK_OCR)
	@$(call require_var,BOOK_RUN,<run-dir>)
	@args=("$(BOOK_RUN)"); \
	if [ -n "$(BOOK_LANGUAGE)" ]; then args+=(--language "$(BOOK_LANGUAGE)"); fi; \
	$(BOOK_OCR) identify "$${args[@]}"
