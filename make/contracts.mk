# Record contract schema exports.
##@ Contracts

.PHONY: check-contracts generate-contracts

check-contracts: ## Check that schemas/ matches the record contracts byte for byte
	@"$(PY)" -m book_ocr.contracts.catalog --root "$(PROJECT_ROOT)"

generate-contracts: ## Regenerate schemas/ from the record contracts after a contract change
	@"$(PY)" -m book_ocr.contracts.catalog --root "$(PROJECT_ROOT)" --write
