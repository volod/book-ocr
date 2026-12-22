"""The package layout's dependency rules: shared layers stay below the two domains.

The source-agnostic core lives in kn-ontology. Recovery reaches the book-specific knowledge
adapters only through the domain's public entry points.
"""

import ast
from collections.abc import Iterator
from pathlib import Path

from tests.paths import PROJECT_ROOT

PACKAGE_ROOT = PROJECT_ROOT / "src" / "book_ocr"
ENTRY_MODULES = {"__init__.py", "__main__.py"}

# Where the knowledge domain's book adapters read recovery internals.
KNOWLEDGE_READS_RECOVERY = {
    "book_ocr.recovery.document",
    "book_ocr.recovery.evaluation",
    "book_ocr.recovery.publication",
    "book_ocr.recovery.resolve",
    "book_ocr.recovery.review",
}


def _module(path: Path) -> str:
    parts = path.relative_to(PACKAGE_ROOT.parent).with_suffix("").parts
    return ".".join(parts[:-1] if parts[-1] == "__init__" else parts)


KNOWLEDGE = "book_ocr.knowledge"
ONTOLOGY_CONTRACTS = "kn_ontology.contracts"
# The key scheme sits beside the contracts: every typed field takes its pattern from it.
ONTOLOGY_KEYS = "kn_ontology.keys"
SHARED_ROOTS = ("book_ocr", "kn_ontology")


def _imports(path: Path) -> Iterator[str]:
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.ImportFrom) and node.module and not node.level:
            yield node.module
        elif isinstance(node, ast.Import):
            yield from (alias.name for alias in node.names)


def _edges(package: str) -> set[tuple[str, str]]:
    """Every (module, imported project module) pair for modules under `package`."""
    found: set[tuple[str, str]] = set()
    for path in sorted((PACKAGE_ROOT.parent / package.replace(".", "/")).rglob("*.py")):
        module = _module(path)
        for target in _imports(path):
            if any(target == root or target.startswith(f"{root}.") for root in SHARED_ROOTS):
                found.add((module, target))
    return found


def _outside(edges: set[tuple[str, str]], *allowed: str) -> list[str]:
    return sorted(
        f"{module} -> {target}"
        for module, target in edges
        if not any(target == root or target.startswith(f"{root}.") for root in allowed)
    )


def test_the_package_root_holds_only_its_entry_modules() -> None:
    modules = {path.name for path in PACKAGE_ROOT.glob("*.py")}
    assert modules == ENTRY_MODULES


def test_support_imports_no_other_layer() -> None:
    assert _outside(_edges("book_ocr.support"), "book_ocr.support") == []


def test_contracts_import_only_support_and_shared_ontology_contracts() -> None:
    edges = _edges("book_ocr.contracts")
    shared = (ONTOLOGY_CONTRACTS, ONTOLOGY_KEYS)
    assert _outside(edges, "book_ocr.contracts", "book_ocr.support", *shared) == []


def test_no_product_module_imports_the_repository_tools() -> None:
    product = {
        path.relative_to(PACKAGE_ROOT).parts[0]
        for path in PACKAGE_ROOT.iterdir()
        if path.is_dir() and path.name not in {"devtools", "__pycache__"}
    }
    leaks = [
        f"{module} -> {target}"
        for name in sorted(product)
        for module, target in _edges(f"book_ocr.{name}")
        if target.startswith("book_ocr.devtools")
    ]
    assert leaks == []


def test_knowledge_reads_recovery_only_through_the_known_seam() -> None:
    reached = {
        ".".join(target.split(".")[:3])
        for _, target in _edges("book_ocr.knowledge")
        if target.startswith("book_ocr.recovery.")
    }
    assert reached <= KNOWLEDGE_READS_RECOVERY, sorted(reached - KNOWLEDGE_READS_RECOVERY)


def test_the_knowledge_core_lives_in_the_installed_library() -> None:
    knowledge = PACKAGE_ROOT / "knowledge"
    assert not (knowledge / "core").exists()
    assert not (knowledge / "core.py").exists()


def test_recovery_reads_knowledge_only_through_its_public_entry_points() -> None:
    reached = sorted(
        f"{module} -> {target}"
        for module, target in _edges("book_ocr.recovery")
        if target.startswith(f"{KNOWLEDGE}.")
    )
    assert reached == []
    lazy = sorted(
        f"{path.relative_to(PACKAGE_ROOT)}: {node.value}"
        for path in (PACKAGE_ROOT / "recovery").rglob("*.py")
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8")))
        if isinstance(node, ast.Constant)
        and isinstance(node.value, str)
        and node.value.startswith(f"{KNOWLEDGE}.")
    )
    assert lazy == []
