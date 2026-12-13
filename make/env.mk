# Locked environment, installed package identity, and distributions.
##@ Environment

.PHONY: bootstrap venv lock kn-ontology-editable doctor run build

bootstrap: ## Create/update .venv from uv.lock with development tools
	@command -v uv >/dev/null 2>&1 || { echo "ERROR: uv is required"; exit 1; }
	@$(WITH_ENV) uv sync --locked --extra dev --python "$(PYTHON_VERSION)"

venv: bootstrap ## Alias for bootstrap

lock: ## Refresh uv.lock after dependency changes
	@$(WITH_ENV) uv lock

kn-ontology-editable: ## Install KN_ONTOLOGY_DIR editable into .venv without changing uv.lock
	@cd "$(PROJECT_ROOT)"; $(WITH_ENV) \
		test -x "$(PY)" || { echo "ERROR: run 'make bootstrap' first"; exit 1; }; \
		if [ -z "$$KN_ONTOLOGY_DIR" ] || [ ! -f "$$KN_ONTOLOGY_DIR/pyproject.toml" ] || \
			[ ! -f "$$KN_ONTOLOGY_DIR/src/kn_ontology/__init__.py" ]; then \
			echo "ERROR: set KN_ONTOLOGY_DIR to a kn-ontology checkout"; exit 1; \
		fi; \
		uv pip install --python "$(PY)" --no-deps --editable "$$KN_ONTOLOGY_DIR"

doctor: ## Verify required tools, files, and the installed package
	@command -v git >/dev/null
	@command -v uv >/dev/null
	@command -v make >/dev/null
	@test -f pyproject.toml -a -f uv.lock -a -f AGENTS.md
	@test -x "$(PY)" || { echo "ERROR: run 'make bootstrap' first"; exit 1; }
	@"$(PY)" -c 'import book_ocr; print(book_ocr.project_info().distribution)'

run: ## Show the installed book-ocr identity
	@test -x "$(VENV)/bin/book-ocr" || { echo "ERROR: run 'make bootstrap' first"; exit 1; }
	@"$(VENV)/bin/book-ocr" info

build: ## Build source and wheel distributions
	@$(WITH_ENV) uv build
