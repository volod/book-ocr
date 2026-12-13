# The source-grounded ontology, term candidates, taxonomy alignment, and knowledge graphs.
##@ Knowledge

.PHONY: book-ocr-ontology book-ocr-term-candidates book-ocr-align-taxonomy \
	book-ocr-knowledge-graph book-ocr-corpus-graph book-ocr-validate-corpus

book-ocr-ontology: ## Publish the source-grounded ontology of BOOK_RUN (BOOK_ONTOLOGY= output file, BOOK_SECTION_CAP=, BOOK_SLUG=, BOOK_REFERENCE_GRAMMAR=)
	@$(REQUIRE_BOOK_OCR)
	@$(call require_var,BOOK_RUN,<run-dir>)
	@args=("$(BOOK_RUN)"); \
	if [ -n "$(BOOK_ONTOLOGY)" ]; then args+=(--out "$(BOOK_ONTOLOGY)"); fi; \
	if [ -n "$(BOOK_SECTION_CAP)" ]; then args+=(--section-cap "$(BOOK_SECTION_CAP)"); fi; \
	if [ -n "$(BOOK_SLUG)" ]; then args+=(--slug "$(BOOK_SLUG)"); fi; \
	if [ -n "$(BOOK_REFERENCE_GRAMMAR)" ]; then args+=(--reference-grammar "$(BOOK_REFERENCE_GRAMMAR)"); fi; \
	$(BOOK_OCR) ontology "$${args[@]}"

book-ocr-term-candidates: ## Publish term proposals for BOOK_RUN (BOOK_TERM_CANDIDATES= output file, BOOK_CANDIDATE_CONFIG=, BOOK_SECTION_CAP=, BOOK_SLUG=, BOOK_REFERENCE_GRAMMAR=)
	@$(REQUIRE_BOOK_OCR)
	@$(call require_var,BOOK_RUN,<run-dir>)
	@args=("$(BOOK_RUN)"); \
	if [ -n "$(BOOK_TERM_CANDIDATES)" ]; then args+=(--out "$(BOOK_TERM_CANDIDATES)"); fi; \
	if [ -n "$(BOOK_CANDIDATE_CONFIG)" ]; then args+=(--candidate-config "$(BOOK_CANDIDATE_CONFIG)"); fi; \
	if [ -n "$(BOOK_SECTION_CAP)" ]; then args+=(--section-cap "$(BOOK_SECTION_CAP)"); fi; \
	if [ -n "$(BOOK_SLUG)" ]; then args+=(--slug "$(BOOK_SLUG)"); fi; \
	if [ -n "$(BOOK_REFERENCE_GRAMMAR)" ]; then args+=(--reference-grammar "$(BOOK_REFERENCE_GRAMMAR)"); fi; \
	$(BOOK_OCR) term-candidates "$${args[@]}"

book-ocr-align-taxonomy: ## Align BOOK_RUN with BOOK_TAXONOMY=<scheme manifest> or reuse its pinned schemes
	@$(REQUIRE_BOOK_OCR)
	@$(call require_var,BOOK_RUN,<run-dir>)
	@args=("$(BOOK_RUN)"); \
	if [ -n "$(BOOK_TAXONOMY)" ]; then args+=(--scheme "$(BOOK_TAXONOMY)"); fi; \
	$(BOOK_OCR) align-taxonomy "$${args[@]}"

book-ocr-knowledge-graph: ## Publish the graph and SKOS of BOOK_RUN (BOOK_GRAPH_DIR=, BOOK_LANGUAGE=, BOOK_SECTION_CAP=, BOOK_SLUG=, BOOK_REFERENCE_GRAMMAR=, BOOK_CANDIDATE_CONFIG=)
	@$(REQUIRE_BOOK_OCR)
	@$(call require_var,BOOK_RUN,<run-dir>)
	@args=("$(BOOK_RUN)"); \
	if [ -n "$(BOOK_GRAPH_DIR)" ]; then args+=(--out "$(BOOK_GRAPH_DIR)"); fi; \
	if [ -n "$(BOOK_LANGUAGE)" ]; then args+=(--language "$(BOOK_LANGUAGE)"); fi; \
	if [ -n "$(BOOK_SECTION_CAP)" ]; then args+=(--section-cap "$(BOOK_SECTION_CAP)"); fi; \
	if [ -n "$(BOOK_SLUG)" ]; then args+=(--slug "$(BOOK_SLUG)"); fi; \
	if [ -n "$(BOOK_REFERENCE_GRAMMAR)" ]; then args+=(--reference-grammar "$(BOOK_REFERENCE_GRAMMAR)"); fi; \
	if [ -n "$(BOOK_CANDIDATE_CONFIG)" ]; then args+=(--candidate-config "$(BOOK_CANDIDATE_CONFIG)"); fi; \
	$(BOOK_OCR) knowledge-graph "$${args[@]}"

book-ocr-corpus-graph: ## Build a corpus from BOOK_VAULT and BOOK_OTHER_VAULT (BOOK_OUTPUT=, BOOK_CORPUS_DECISIONS=)
	@$(REQUIRE_BOOK_OCR)
	@test -n "$(BOOK_VAULT)" -a -n "$(BOOK_OTHER_VAULT)" || { echo "ERROR: set BOOK_VAULT and BOOK_OTHER_VAULT"; exit 2; }
	@args=("$(BOOK_VAULT)" "$(BOOK_OTHER_VAULT)"); \
	if [ -n "$(BOOK_OUTPUT)" ]; then args+=(--out "$(BOOK_OUTPUT)"); fi; \
	if [ -n "$(BOOK_CORPUS_DECISIONS)" ]; then args+=(--decisions "$(BOOK_CORPUS_DECISIONS)"); fi; \
	$(BOOK_OCR) corpus-graph "$${args[@]}"

book-ocr-validate-corpus: ## Check a corpus vault at BOOK_DIR without rewriting it
	@$(REQUIRE_BOOK_OCR)
	@$(call require_var,BOOK_DIR,<corpus-vault>)
	@$(BOOK_OCR) validate-corpus "$(BOOK_DIR)"
