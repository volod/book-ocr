# Compare recovered scans of one edition, merge their best pages, approve a result, and decide its
# bibliographic fields with the operator.
##@ Multi-Scan Recovery

.PHONY: compare-scan merge-scan approve-scan identify-scan

# GNU Make treats positional result directories as more goals. When one of these targets is
# asked for, every other goal is its argument and does nothing on its own.
multiscan_goal := $(firstword $(filter compare-scan merge-scan approve-scan identify-scan,$(MAKECMDGOALS)))
ifneq ($(multiscan_goal),)
multiscan_args := $(filter-out $(multiscan_goal),$(MAKECMDGOALS))
ifneq ($(multiscan_args),)
.PHONY: $(multiscan_args)
$(multiscan_args): $(multiscan_goal)
	@:
endif
endif
# Each argument single-quoted for the shell, an embedded quote closed and reopened.
multiscan_quoted = $(foreach item,$(multiscan_args),'$(subst ','"'"',$(item))')

compare-scan: ## Compare recovered scans of one edition (make compare-scan RESULT RESULT...; SCAN_OUT=)
	@$(REQUIRE_BOOK_OCR)
	@args=($(multiscan_quoted)); \
	if [ -n "$(SCAN_OUT)" ]; then args+=(--out "$(SCAN_OUT)"); fi; \
	$(BOOK_OCR) scan-compare "$${args[@]}"

merge-scan: ## Merge the best pages of recovered scans and publish them (make merge-scan RESULT RESULT...; SCAN_OUT= resumes; SCAN_OVERRIDE_EDITION=<reason> merges another edition)
	@SCAN_OUT="$(SCAN_OUT)" SCAN_OVERRIDE_EDITION="$(SCAN_OVERRIDE_EDITION)" \
		bash "$(PROJECT_ROOT)/scripts/multi-scan/merge.sh" $(multiscan_quoted)

approve-scan: ## Assisted approval of one result (make approve-scan RESULT; SCAN_SAMPLE=8, SCAN_SEED=, SCAN_REVIEWER=, SCAN_STATUS=1)
	@$(REQUIRE_BOOK_OCR)
	@args=($(multiscan_quoted)); \
	if [ -n "$(SCAN_SAMPLE)" ]; then args+=(--sample "$(SCAN_SAMPLE)"); fi; \
	if [ -n "$(SCAN_SEED)" ]; then args+=(--seed "$(SCAN_SEED)"); fi; \
	if [ -n "$(SCAN_REVIEWER)" ]; then args+=(--reviewer "$(SCAN_REVIEWER)"); fi; \
	if [ "$(SCAN_AGENT_ONLY)" = 1 ]; then args+=(--agent-only); fi; \
	if [ -n "$(SCAN_STATUS)" ]; then args+=(--status); fi; \
	$(BOOK_OCR) scan-approve "$${args[@]}"

identify-scan: ## Decide a result's bibliographic fields (make identify-scan RESULT; SCAN_REVIEWER=, SCAN_PROPOSAL=)
	@$(REQUIRE_BOOK_OCR)
	@args=($(multiscan_quoted)); \
	if [ -n "$(SCAN_REVIEWER)" ]; then args+=(--reviewer "$(SCAN_REVIEWER)"); fi; \
	if [ -n "$(SCAN_PROPOSAL)" ]; then args+=(--proposal "$(SCAN_PROPOSAL)"); fi; \
	$(BOOK_OCR) scan-identify "$${args[@]}"

.PHONY: agent-recheck
agent-recheck: ## Apply agent corrections and republish a merge (SCAN_OUT=DIR SCAN_EDITS=FILE)
	@$(REQUIRE_BOOK_OCR)
	@bash "$(PROJECT_ROOT)/scripts/multi-scan/agent-recheck.sh" "$(SCAN_OUT)" "$(SCAN_EDITS)"

.PHONY: recovery-release
recovery-release: ## Create an offline ZIP from a published merge (SCAN_OUT=DIR, RELEASE_ZIP=FILE)
	@$(REQUIRE_BOOK_OCR)
	@test -n "$(SCAN_OUT)" || { echo 'Set SCAN_OUT to a published merge directory.' >&2; exit 2; }
	@$(BOOK_OCR) recovery-release "$(SCAN_OUT)" $(if $(RELEASE_ZIP),--output "$(RELEASE_ZIP)")
