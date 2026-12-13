# Obsidian app harness: both Obsidian checklists checked through a pinned app, network off.
##@ Obsidian Harness

.PHONY: book-obsidian-harness-install book-obsidian-harness

book-obsidian-harness-install: ## Download and verify the pinned Obsidian, plugins, and engine into DATA_DIR; build the container image (needs network and Docker)
	@bash "$(PROJECT_ROOT)/scripts/obsidian-harness/harness.sh" install

book-obsidian-harness: ## Check both Obsidian checklists in the pinned app (HARNESS_PROFILES=<dir of profile vaults>, HARNESS_APP_VAULT=<vault>, HARNESS_CORPUS=<vault>, HARNESS_BOOK=aerospace-engineering)
	@bash "$(PROJECT_ROOT)/scripts/obsidian-harness/harness.sh" run "$(or $(HARNESS_BOOK),aerospace-engineering)"
