"""Run with an installed wheel from an empty working directory outside the checkout."""

import json
import os
import subprocess
import sys
from importlib.resources import files
from importlib.util import find_spec
from pathlib import Path

import pymupdf
from kn_ontology import project_info as ontology_info

from book_ocr.contracts.keys import document_key
from book_ocr.contracts.markers import MARKER
from book_ocr.contracts.projection import (
    BOOK_OCR_PARSER,
    CITATION_SUFFIX,
    LOCAL_ONLY,
    REFERENCE_SIDECAR_SUFFIX,
    SOURCE_METADATA_SUFFIX,
    PdfCitations,
)
from book_ocr.contracts.references import BookReferences
from book_ocr.contracts.scan_condition import ScanCondition
from book_ocr.contracts.structure import ITEM_KINDS
from book_ocr.knowledge import OntologyProfile, build_knowledge_graph, build_ontology
from book_ocr.knowledge_package import read_package
from book_ocr.recovery.document.structure.build import build_structure
from book_ocr.recovery.pipeline.runner import resume_run
from book_ocr.recovery.publication.projection.build import project_corpus
from book_ocr.recovery.publication.validate.check import validate_book
from book_ocr.recovery.publication.vault.build import RenderOptions, build_vault
from book_ocr.recovery.resolve.io import read_resolved
from book_ocr.recovery.review.build import build_review_queue
from book_ocr.recovery.review.constants import CLEAR_DECISION
from book_ocr.recovery.review.decide import apply_review_decision
from book_ocr.recovery.review.io import read_queue
from book_ocr.testing import ontology_pages, scan_condition_pages
from book_ocr.testing.knowledge_package import write_fixture_package
from book_ocr.testing.pdf_recognition import COLUMN_ORDER, LINES, TABLE, write_controls
from book_ocr.testing.projected import PageFragment, write_projected_document
from book_ocr.testing.review_run import write_orphaned_queue
from book_ocr.testing.scan import make_scan
from book_ocr.testing.synthetic_book import begin, make_registry, write_scan


def verify_projection(corpus: Path) -> tuple[int, int]:
    documents = sorted(corpus.glob("*.md"))
    markers = 0
    for doc in documents:
        text = doc.read_text(encoding="utf-8")
        citations = PdfCitations.model_validate_json(doc.with_suffix(CITATION_SUFFIX).read_bytes())
        assert citations.parser == BOOK_OCR_PARSER and citations.doc_id == document_key(doc.name)
        assert citations.pages[0].char_start == 0 and citations.pages[-1].char_end == len(text)
        for previous, following in zip(citations.pages, citations.pages[1:], strict=False):
            assert previous.char_end == following.char_start
        refs = BookReferences.model_validate_json(
            doc.with_name(doc.name + REFERENCE_SIDECAR_SUFFIX).read_bytes()
        )
        assert refs.doc_id == doc.stem
        assert all(row.kind in ITEM_KINDS for row in refs.technical_blocks)
        metadata = json.loads(doc.with_name(doc.name + SOURCE_METADATA_SUFFIX).read_bytes())
        assert metadata["licence"] == LOCAL_ONLY
        markers += len(MARKER.findall(text))
    return len(documents), markers


def verify_api(root: Path) -> None:
    scan = write_scan(root / "source" / "synthetic.pdf")
    registry = make_registry(kill=True)
    run = begin(scan, root / "recovery", registry)
    resumed = resume_run(run, registry=registry)
    assert resumed.outcomes.get("cached", 0) > 0 and resumed.manifest.n_pages == 11
    build_review_queue(run)
    build_structure(run)
    vault = build_vault(run, RenderOptions(output=root / "vault"))
    assert validate_book(vault, run).ok
    corpus = root / "corpus"
    project_corpus(run, corpus, licence=LOCAL_ONLY)
    assert verify_projection(corpus) == (5, 3)
    assert not project_corpus(run, corpus, licence=LOCAL_ONLY).revisions
    print(
        "API: 11 pages, interrupted and resumed, valid vault, 5 documents, 3 markers, 0 revisions"
    )


def verify_fixtures(root: Path) -> None:
    planted = root / "planted"
    write_projected_document(planted, [PageFragment(2, "p0002-b0000", "Planted gauge.")])
    assert verify_projection(planted) == (1, 0)
    queue = write_orphaned_queue(root / "orphan")
    assert read_queue(queue).entries[0].priors[0].reason == "block_changed"
    apply_review_decision(queue, 0, CLEAR_DECISION)


def command(*args: str | Path) -> str:
    result = subprocess.run(
        [str(Path(sys.executable).with_name("book-ocr")), *(str(arg) for arg in args)],
        check=True,
        capture_output=True,
        text=True,
    )
    return result.stdout


def verify_cli(root: Path) -> None:
    scan = make_scan(root / "source" / "small.pdf")
    configuration = root / "fixture.json"
    configuration.write_text(
        json.dumps(
            {
                "max_attempts": 1,
                "stages": [
                    {"name": "render"},
                    {"name": "fake-ocr", "params": {"fail_pages": [3]}},
                ],
            }
        )
    )
    assert "dry run ok" in command("run", scan, "--config", configuration, "--dry-run")
    assert not (root / ".data").exists()
    command("run", scan, "--config", configuration)
    (run,) = (root / ".data" / "book-ocr").iterdir()
    status = command("status", run, "--show", "open")
    assert "p0003" in status and "failed(1:" in status
    assert "cached 11" in command("run", "--resume", run)
    print("CLI: dry run, 6 pages, 1 planted failure, 11 cached stage results on resume")


# The hybrid route of `samples/hybrid-pdf/recovery.yaml`, which the wheel does not install.
_HYBRID = {
    "stages": [
        {"name": "render", "params": {"colorspace": "rgb"}},
        {"name": "signals"},
        {"name": "hybrid", "params": {"ocr_language": "eng"}},
        {"name": "blocks"},
        {
            "name": "resolve",
            "params": {
                "primary": {"stage": "hybrid", "engine": "pdf-native", "variant": "original"}
            },
        },
    ]
}


def verify_ontology(root: Path) -> None:
    """The planted ontology book through the installed API and the installed commands."""
    library = root / "ontology-library"
    library.mkdir()
    run = ontology_pages.ontology_run(
        ontology_pages.ontology_pdf(library / "planted.pdf"), root / "ontology-runs"
    )
    build_review_queue(run)
    build_structure(run)
    record = build_ontology(run)
    assert {concept.key for concept in record.concepts} == ontology_pages.CONCEPTS
    graph = build_knowledge_graph(run, language="en")
    assert graph.nodes and graph.edges
    assert "concept(s)" in command("ontology", run)
    assert "knowledge graph" in command("knowledge-graph", run, "--language", "en")
    assert (run / "ontology" / "book.ttl").is_file()
    print(f"Ontology: {len(record.concepts)} planted concepts, graph {len(graph.edges)} edges")
    for profile in OntologyProfile:
        vault = root / profile.value
        result = command("render", run, "--output", vault, "--ontology-profile", profile.value)
        assert "validate ok" in result
    print(f"Vaults: {len(OntologyProfile)} ontology profiles rendered and validated")


def verify_package(root: Path) -> None:
    """The consumer fixture package through the installed API and `validate-package`."""
    archive = write_fixture_package(root / "package")
    package = read_package(archive)
    assert package.manifest.schema_version == "3.0.0"
    assert package.manifest.licence == LOCAL_ONLY
    assert package.manifest.kn_ontology_version == ontology_info().version
    output = command("validate-package", archive)
    assert package.package_sha256 in output and package.manifest.identity.citation in output
    roles = {member.role for member in package.manifest.members}
    assert {
        "document", "ontology", "skos", "mappings", "graph", "review-summary", "identity",
        "anchors", "publication-history", "segmentation",
    } <= roles  # fmt: skip
    print(f"Package: {len(package.manifest.members)} members verified, {package.manifest.licence}")
    condition = read_package(scan_condition_pages.write_condition_package(root / "condition"))
    member = f"corpus/scan-condition-{condition.manifest.source.sha256}.json"
    record = ScanCondition.model_validate_json(condition.member(member))
    copies = {row.pdf_page: row.other_pdf_page for row in record.defects if row.kind == "duplicate"}
    assert copies == scan_condition_pages.REPEATED
    gaps = [row for row in record.defects if row.kind == "missing-pages"]
    assert [(row.printed_first, row.printed_last) for row in gaps] == [
        scan_condition_pages.GAP_PRINTED
    ]
    print(f"Scan condition: {record.counts}")


def verify_pdf_forms(root: Path) -> None:
    """Native, raster, and mixed controls through the installed hybrid route."""
    controls = write_controls(root / "controls")
    paired = root / "controls" / "paired.pdf"
    with pymupdf.open() as document:
        for path in controls.values():
            with pymupdf.open(path) as source:
                document.insert_pdf(source)
        document.save(paired)
    profile = root / "hybrid.json"
    profile.write_text(json.dumps(_HYBRID), encoding="utf-8")
    out = root / "pdf-runs"
    command("run", paired, "--config", profile, "--out-dir", out)
    (run,) = out.iterdir()
    expected = [LINES[index].text for index in COLUMN_ORDER]
    expected.append("\n".join(" | ".join(row) for row in TABLE))
    for page in (1, 2, 3):
        resolved = read_resolved(run / "pages" / f"p{page:04d}" / "resolved.json")
        assert [block.text for block in resolved.blocks] == expected, page
    print("PDF forms: native, raster, and mixed controls read in column order with the table")


def main() -> None:
    assert find_spec("llb") is None
    assert files("book_ocr").joinpath("py.typed").is_file()
    assert files("kn_ontology").joinpath("py.typed").is_file()
    for asset in ("worksheet.html", "worksheet.css", "worksheet.js", "flow.js"):
        assert files("book_ocr.recovery.evaluation.pilot.worksheet").joinpath(asset).is_file()
    os.environ.pop("DATA_DIR", None)
    root = Path.cwd()
    verify_api(root)
    verify_fixtures(root)
    verify_cli(root)
    verify_ontology(root)
    verify_package(root)
    verify_pdf_forms(root)


if __name__ == "__main__":
    main()
