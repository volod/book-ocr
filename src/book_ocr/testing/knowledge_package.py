"""A knowledge package of the planted ontology book, for a consumer's import tests.

The six planted pages give accepted concepts, aliases, and relationships, open proposals, an
unresolved reading that stays a marker token, and mappings to two planted reference schemes, so
every package member has content. Everything runs on the CPU with planted engines.
"""

from pathlib import Path

from book_ocr.contracts.projection import LOCAL_ONLY
from book_ocr.knowledge.taxonomy.build import align_taxonomy
from book_ocr.knowledge_package.build import write_package
from book_ocr.recovery.document.structure.build import build_structure
from book_ocr.recovery.review.build import build_review_queue
from book_ocr.testing.ontology_pages import ontology_pdf, ontology_run
from book_ocr.testing.taxonomy_scheme import planted_schemes

FIXTURE_LANGUAGE = "en"
FIXTURE_NAME = "planted"


def planted_package_run(root: Path) -> Path:
    """Recover, structure, align, and queue the planted book under ``root``; return the run."""
    library = root / "library"
    library.mkdir(parents=True, exist_ok=True)
    run = ontology_run(ontology_pdf(library / f"{FIXTURE_NAME}.pdf"), root / "runs")
    build_structure(run)
    schemes = root / "schemes"
    schemes.mkdir(parents=True, exist_ok=True)
    align_taxonomy(run, planted_schemes(schemes))
    build_review_queue(run)
    return run


def write_fixture_package(root: Path, *, licence: str = LOCAL_ONLY, archive: bool = True) -> Path:
    """Write the planted book's package under ``root`` and return its path.

    ``archive`` writes `package/planted.zip`; otherwise the directory `package/planted`.
    """
    name = f"{FIXTURE_NAME}.zip" if archive else FIXTURE_NAME
    run = planted_package_run(root)
    return write_package(run, root / "package" / name, licence, language=FIXTURE_LANGUAGE).path
