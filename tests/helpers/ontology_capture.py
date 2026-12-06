"""Capture both planted books through the public record and vault writers."""

from pathlib import Path
from shutil import copytree

import pymupdf
import pytest

from book_ocr.knowledge import (
    align_taxonomy,
    build_knowledge_graph,
    build_ontology,
    build_term_candidates,
    write_knowledge_graph,
    write_ontology,
    write_term_candidates,
)
from book_ocr.knowledge.core.vault.metadata import OntologyProfile
from book_ocr.knowledge.corpus.build import build_corpus
from book_ocr.knowledge.taxonomy.decisions import save_mapping_decision
from book_ocr.knowledge_package.build import write_package
from book_ocr.knowledge_package.verify import verify_package
from book_ocr.recovery.document.structure.build import build_structure
from book_ocr.recovery.publication.vault.build import RenderOptions, build_vault
from book_ocr.recovery.review.build import build_review_queue
from book_ocr.recovery.review.lock import review_lock
from book_ocr.testing import ontology_pages as planted
from book_ocr.testing.taxonomy_scheme import ROOT, planted_schemes


def prepare(root: Path) -> tuple[Path, Path]:
    library = root / "library"
    library.mkdir(parents=True)
    left = planted.ontology_run(planted.ontology_pdf(library / "planted.pdf"), root / "runs")
    other = planted.ontology_pdf(library / "second.pdf")
    changed = other.with_name("second-edition.pdf")
    with pymupdf.open(other) as pdf:
        pdf.set_metadata({"title": "Second planted book"})
        pdf.save(changed, garbage=3, deflate=True, no_new_id=True)
    pages = planted.layout()
    pages[2] = tuple(
        (*row[:-1], "Dry mass: A dry mixture used in a laboratory.")
        if row[-1].startswith("Dry mass:")
        else row
        for row in pages[2]
    )
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(planted, "layout", lambda: pages)
        right = planted.ontology_run(changed, root / "runs")
    for run in (left, right):
        build_structure(run)
    schemes = root / "schemes"
    schemes.mkdir()
    inputs = planted_schemes(schemes)
    for run in (left, right):
        alignment = align_taxonomy(run, inputs)
        with review_lock(run):
            for item in alignment.mappings:
                if item.kind == "exactMatch" and item.reference_id in {ROOT + "geo", "direct"}:
                    save_mapping_decision(run, item.mapping_id, "accepted")
    return left, right


def capture(root: Path, left: Path, right: Path) -> None:
    """Write all records plus vaults, with fixed output names on each capture."""
    for run, label in ((left, "left"), (right, "right")):
        build_review_queue(run, cross_check=True)
        copytree(run / "review", root / "review" / label)
        records = root / "records" / label
        records.mkdir(parents=True)
        align_taxonomy(run, output=records / "mappings.json")
        write_ontology(build_ontology(run), records / "ontology.json")
        write_term_candidates(build_term_candidates(run), records / "term-candidates.json")
        write_knowledge_graph(build_knowledge_graph(run), records)
    build_vault(left, RenderOptions(output=root / "reading"))
    vaults = {
        profile: build_vault(left, RenderOptions(output=root / profile, ontology_profile=profile))
        for profile in OntologyProfile
    }
    companion = build_vault(
        right, RenderOptions(output=root / "companion", ontology_profile=OntologyProfile.ONTOMARK)
    )
    build_corpus([vaults[OntologyProfile.OPEN_ONTOLOGIES], companion], root / "corpus")
    package = write_package(left, root / "package", "local-only", language="en")
    assert verify_package(package.path) == package.manifest
