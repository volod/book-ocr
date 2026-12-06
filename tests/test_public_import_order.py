"""Each public entry module imports first, in a fresh interpreter, as a consumer would import it.

The test suite imports modules in its own order, so an import cycle between packages hid until
the installed wheel imported `book_ocr.recovery.publication.projection.build` first. Each module
here is the first import of its own interpreter.
"""

import subprocess
import sys

import pytest

# The library interface the specification names, the ontology entry points, and the CLI app.
_PUBLIC = (
    "book_ocr.recovery.pipeline.runner",
    "book_ocr.recovery.review.build",
    "book_ocr.recovery.review.io",
    "book_ocr.recovery.review.decide",
    "book_ocr.recovery.document.structure.build",
    "book_ocr.recovery.publication.vault.build",
    "book_ocr.recovery.publication.validate.check",
    "book_ocr.recovery.publication.projection.build",
    "book_ocr.knowledge",
    "book_ocr.knowledge.graph.build",
    "book_ocr.contracts.catalog",
    "book_ocr.cli",
)


@pytest.mark.parametrize("module", _PUBLIC)
def test_a_public_module_imports_first(module: str) -> None:
    result = subprocess.run(
        [sys.executable, "-I", "-c", f"import {module}"],
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr.strip().splitlines()[-1:]


def test_package_exports_still_resolve() -> None:
    code = (
        "from book_ocr.recovery.publication.projection import project_corpus\n"
        "from book_ocr.recovery.publication.vault import RenderOptions, build_vault\n"
        "from book_ocr.knowledge import build_ontology, skos_turtle\n"
        "assert all(callable(item) for item in (project_corpus, build_vault, build_ontology))\n"
        "assert RenderOptions and skos_turtle\n"
    )
    result = subprocess.run(
        [sys.executable, "-I", "-c", code], capture_output=True, text=True, check=False
    )
    assert result.returncode == 0, result.stderr
