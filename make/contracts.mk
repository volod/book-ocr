# Record contract schema exports and the key registry manifest.
##@ Contracts

.PHONY: check-contracts generate-contracts

check-contracts: ## Check schemas/ and registry/ against the contracts byte for byte
	@"$(PY)" -m book_ocr.contracts.catalog --root "$(PROJECT_ROOT)"

generate-contracts: ## Regenerate schemas/ and registry/ after a contract or key change
	@"$(PY)" -m book_ocr.contracts.catalog --root "$(PROJECT_ROOT)" --write
