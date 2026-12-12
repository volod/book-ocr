# Shared variables and recipe helpers for book-ocr make targets.
VENV := $(PROJECT_ROOT)/.venv
PY := $(VENV)/bin/python
PYTHON_VERSION ?= 3.12
DATA_DIR ?= .data
DATA_ROOT := $(if $(filter /%,$(DATA_DIR)),$(DATA_DIR),$(PROJECT_ROOT)/$(DATA_DIR))

# Tool caches live under DATA_DIR so the project root stays clean.
export RUFF_CACHE_DIR := $(DATA_ROOT)/cache/ruff
export MYPY_CACHE_DIR := $(DATA_ROOT)/cache/mypy
PYTEST_CACHE := -o cache_dir=$(DATA_ROOT)/cache/pytest

# Prefix for a recipe line that needs .env, DATA_DIR, and the uv link mode resolved.
WITH_ENV = source "$(PROJECT_ROOT)/scripts/shared/common.sh"; bocr_load_env;

# The installed command, run with `.env` and DATA_DIR resolved the way every direct uv call is.
BOOK_OCR = $(WITH_ENV) "$(VENV)/bin/book-ocr"

# Recipe guards. Usage: @$(REQUIRE_BOOK_OCR) and @$(call require_var,BOOK_RUN,<run-dir>).
REQUIRE_BOOK_OCR = test -x "$(VENV)/bin/book-ocr" || \
	{ echo "ERROR: .venv missing -- run 'make bootstrap' first"; exit 1; }
require_var = test -n "$($(1))" || { echo "ERROR: set $(1)=$(2)"; exit 2; }
