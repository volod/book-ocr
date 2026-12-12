# book-ocr developer and operator entrypoints. Targets live in make/*.mk, grouped by their `##@`
# sections; `make help` lists them in include order.
SHELL := /bin/bash
PROJECT_ROOT := $(patsubst %/,%,$(dir $(abspath $(lastword $(MAKEFILE_LIST)))))

.DEFAULT_GOAL := help

include $(PROJECT_ROOT)/make/config.mk
include $(PROJECT_ROOT)/make/gates.mk
include $(PROJECT_ROOT)/make/env.mk
include $(PROJECT_ROOT)/make/checks.mk
include $(PROJECT_ROOT)/make/docs.mk
include $(PROJECT_ROOT)/make/contracts.mk
include $(PROJECT_ROOT)/make/recovery.mk
include $(PROJECT_ROOT)/make/multiscan.mk
include $(PROJECT_ROOT)/make/publication.mk
include $(PROJECT_ROOT)/make/knowledge.mk
include $(PROJECT_ROOT)/make/evaluation.mk
include $(PROJECT_ROOT)/make/obsidian-harness.mk

##@ General
.PHONY: help
help: ## List available targets
	@awk -f "$(PROJECT_ROOT)/make/help.awk" $(MAKEFILE_LIST)
