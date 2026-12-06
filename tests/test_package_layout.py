"""The package layout's dependency rules: shared layers stay below the two domains.

The knowledge domain's `core` is kn-ontology's staging copy: it must stay self-contained, so it
can leave the package as a relocation. Recovery reaches knowledge only through the domain's
public entry points, never a module inside it.
"""

import ast
import sys
from collections.abc import Iterator
from pathlib import Path

from tests.paths import PROJECT_ROOT

PACKAGE_ROOT = PROJECT_ROOT / "src" / "book_ocr"
ENTRY_MODULES = {"__init__.py", "__main__.py"}

# Where the knowledge domain's book adapters still read recovery internals. The core reads none;
# this set must not grow.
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
CORE = f"{KNOWLEDGE}.core"
# Everything the core may import besides the standard library and itself: its third-party
# runtime dependencies, the contract base, and the five ontology-family contracts.
CORE_THIRD_PARTY = frozenset({"pydantic", "rdflib", "yaml"})
CORE_CONTRACTS = frozenset(
    f"book_ocr.contracts.{name}"
    for name in ("base", "ontology", "term_candidates", "taxonomy", "graph", "corpus_graph")
)


def _imports(path: Path) -> Iterator[str]:
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.ImportFrom) and node.module and not node.level:
            yield node.module
        elif isinstance(node, ast.Import):
            yield from (alias.name for alias in node.names)


def _edges(package: str) -> set[tuple[str, str]]:
    """Every (module, imported book_ocr module) pair for the modules under `package`."""
    found: set[tuple[str, str]] = set()
    for path in sorted((PACKAGE_ROOT.parent / package.replace(".", "/")).rglob("*.py")):
        module = _module(path)
        for target in _imports(path):
            if target == "book_ocr" or target.startswith("book_ocr."):
                found.add((module, target))
    return found


def _all_imports(package: str) -> set[tuple[str, str]]:
    """Every (module, imported module) pair under ``package``, third-party and stdlib too."""
    folder = PACKAGE_ROOT.parent / package.replace(".", "/")
    return {(_module(path), target) for path in folder.rglob("*.py") for target in _imports(path)}


def core_leaks(edges: set[tuple[str, str]]) -> list[str]:
    """Imports of the core that kn-ontology could not carry."""

    def allowed(target: str) -> bool:
        top = target.split(".")[0]
        if top != "book_ocr":
            return top in sys.stdlib_module_names or top in CORE_THIRD_PARTY
        return target in CORE_CONTRACTS or target == CORE or target.startswith(f"{CORE}.")

    return sorted(f"{module} -> {target}" for module, target in edges if not allowed(target))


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


def test_contracts_import_only_support() -> None:
    edges = _edges("book_ocr.contracts")
    assert _outside(edges, "book_ocr.contracts", "book_ocr.support") == []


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


def test_the_knowledge_core_is_self_contained() -> None:
    edges = _all_imports(CORE)
    assert edges, "the core holds modules"
    assert core_leaks(edges) == []


def test_the_core_check_refuses_a_planted_recovery_import() -> None:
    planted = {(f"{CORE}.port", "book_ocr.recovery.review.lock")}
    assert core_leaks(_all_imports(CORE) | planted) == [
        f"{CORE}.port -> book_ocr.recovery.review.lock"
    ]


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
