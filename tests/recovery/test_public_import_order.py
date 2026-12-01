"""Each public entry module imports first, in a fresh interpreter, as a consumer would import it.

The test suite imports modules in its own order, so an import cycle between packages hid until
the installed wheel imported `book_ocr.project.build` first. Each module here is the first import
of its own interpreter.
"""

import subprocess
import sys

import pytest

# The library interface the specification names, the ontology entry points, and the CLI app.
_PUBLIC = (
    "book_ocr.runner",
    "book_ocr.review.build",
    "book_ocr.review.io",
    "book_ocr.review.decide",
    "book_ocr.structure.build",
    "book_ocr.render.build",
    "book_ocr.validate.check",
    "book_ocr.project.build",
    "book_ocr.ontology",
    "book_ocr.ontology.graph",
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
        "from book_ocr.project import project_corpus\n"
        "from book_ocr.render import RenderOptions, build_vault\n"
        "from book_ocr.ontology import build_ontology, skos_turtle\n"
        "assert all(callable(item) for item in (project_corpus, build_vault, build_ontology))\n"
        "assert RenderOptions and skos_turtle\n"
    )
    result = subprocess.run(
        [sys.executable, "-I", "-c", code], capture_output=True, text=True, check=False
    )
    assert result.returncode == 0, result.stderr
