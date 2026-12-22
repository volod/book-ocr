# Publish a recovered run: the Obsidian vault and its check, the retrieval corpus, and the package.
##@ Publication

.PHONY: book-ocr-render book-ocr-validate book-ocr-project book-ocr-package \
	book-ocr-validate-package

book-ocr-render: ## Render BOOK_RUN as an Obsidian vault (BOOK_OUTPUT=, BOOK_SOURCE_POLICY=symlink|copy|reference, BOOK_PAGE_FALLBACK=1, BOOK_SECTION_CAP=, BOOK_SLUG=, BOOK_REFERENCE_GRAMMAR=, BOOK_CANDIDATE_CONFIG=, BOOK_ONTOLOGY_PROFILE=)
	@$(REQUIRE_BOOK_OCR)
	@$(call require_var,BOOK_RUN,<run-dir>)
	@args=("$(BOOK_RUN)" --source-policy "$(or $(BOOK_SOURCE_POLICY),symlink)"); \
	if [ -n "$(BOOK_OUTPUT)" ]; then args+=(--output "$(BOOK_OUTPUT)"); fi; \
	if [ -n "$(BOOK_PAGE_FALLBACK)" ]; then args+=(--page-fallback); fi; \
	if [ -n "$(BOOK_SECTION_CAP)" ]; then args+=(--section-cap "$(BOOK_SECTION_CAP)"); fi; \
	if [ -n "$(BOOK_SLUG)" ]; then args+=(--slug "$(BOOK_SLUG)"); fi; \
	if [ -n "$(BOOK_REFERENCE_GRAMMAR)" ]; then args+=(--reference-grammar "$(BOOK_REFERENCE_GRAMMAR)"); fi; \
	if [ -n "$(BOOK_CANDIDATE_CONFIG)" ]; then args+=(--candidate-config "$(BOOK_CANDIDATE_CONFIG)"); fi; \
	if [ -n "$(BOOK_ONTOLOGY_PROFILE)" ]; then args+=(--ontology-profile "$(BOOK_ONTOLOGY_PROFILE)"); fi; \
	$(BOOK_OCR) render "$${args[@]}"

book-ocr-validate: ## Validate a rendered vault at BOOK_DIR and write its processing report (BOOK_RUN= when the vault is outside the run)
	@$(REQUIRE_BOOK_OCR)
	@$(call require_var,BOOK_DIR,<book-dir>)
	@args=("$(BOOK_DIR)"); \
	if [ -n "$(BOOK_RUN)" ]; then args+=(--run "$(BOOK_RUN)"); fi; \
	$(BOOK_OCR) validate "$${args[@]}"

book-ocr-project: ## Project BOOK_RUN into a retrieval corpus at BOOK_CORPUS (BOOK_LICENCE=redistributable|local-only required, BOOK_LANGUAGE=, BOOK_SECTION_CAP=, BOOK_SLUG=, BOOK_REFERENCE_GRAMMAR=, BOOK_HISTORY=<earlier history record or package>, BOOK_HISTORY_ID=)
	@$(REQUIRE_BOOK_OCR)
	@$(call require_var,BOOK_RUN,<run-dir>)
	@$(call require_var,BOOK_CORPUS,<corpus-dir>)
	@$(call require_var,BOOK_LICENCE,redistributable|local-only)
	@args=("$(BOOK_RUN)" --out "$(BOOK_CORPUS)" --licence "$(BOOK_LICENCE)"); \
	if [ -n "$(BOOK_LANGUAGE)" ]; then args+=(--language "$(BOOK_LANGUAGE)"); fi; \
	if [ -n "$(BOOK_SECTION_CAP)" ]; then args+=(--section-cap "$(BOOK_SECTION_CAP)"); fi; \
	if [ -n "$(BOOK_SLUG)" ]; then args+=(--slug "$(BOOK_SLUG)"); fi; \
	if [ -n "$(BOOK_REFERENCE_GRAMMAR)" ]; then args+=(--reference-grammar "$(BOOK_REFERENCE_GRAMMAR)"); fi; \
	if [ -n "$(BOOK_HISTORY)" ]; then args+=(--history "$(BOOK_HISTORY)"); fi; \
	if [ -n "$(BOOK_HISTORY_ID)" ]; then args+=(--history-id "$(BOOK_HISTORY_ID)"); fi; \
	$(BOOK_OCR) project "$${args[@]}"

book-ocr-package: ## Package BOOK_RUN for a consumer at BOOK_PACKAGE (default DATA_DIR/book-ocr/packages/<run>.zip; BOOK_LICENCE=redistributable|local-only required, BOOK_LANGUAGE=, BOOK_SECTION_CAP=, BOOK_SLUG=, BOOK_REFERENCE_GRAMMAR=, BOOK_CANDIDATE_CONFIG=, BOOK_HISTORY=<earlier package or history record>, BOOK_HISTORY_ID=)
	@$(REQUIRE_BOOK_OCR)
	@$(call require_var,BOOK_RUN,<run-dir>)
	@$(call require_var,BOOK_LICENCE,redistributable|local-only)
	@out="$(or $(BOOK_PACKAGE),$(DATA_ROOT)/book-ocr/packages/$(notdir $(patsubst %/,%,$(BOOK_RUN))).zip)"; \
	mkdir -p "$$(dirname "$$out")"; \
	args=("$(BOOK_RUN)" --out "$$out" --licence "$(BOOK_LICENCE)"); \
	if [ -n "$(BOOK_LANGUAGE)" ]; then args+=(--language "$(BOOK_LANGUAGE)"); fi; \
	if [ -n "$(BOOK_SECTION_CAP)" ]; then args+=(--section-cap "$(BOOK_SECTION_CAP)"); fi; \
	if [ -n "$(BOOK_SLUG)" ]; then args+=(--slug "$(BOOK_SLUG)"); fi; \
	if [ -n "$(BOOK_REFERENCE_GRAMMAR)" ]; then args+=(--reference-grammar "$(BOOK_REFERENCE_GRAMMAR)"); fi; \
	if [ -n "$(BOOK_CANDIDATE_CONFIG)" ]; then args+=(--candidate-config "$(BOOK_CANDIDATE_CONFIG)"); fi; \
	if [ -n "$(BOOK_HISTORY)" ]; then args+=(--history "$(BOOK_HISTORY)"); fi; \
	if [ -n "$(BOOK_HISTORY_ID)" ]; then args+=(--history-id "$(BOOK_HISTORY_ID)"); fi; \
	$(BOOK_OCR) package "$${args[@]}"

book-ocr-validate-package: ## Verify the knowledge package at BOOK_PACKAGE against its manifest, contracts, and class
	@$(REQUIRE_BOOK_OCR)
	@$(call require_var,BOOK_PACKAGE,<package-dir-or-zip>)
	@$(BOOK_OCR) validate-package "$(BOOK_PACKAGE)"
