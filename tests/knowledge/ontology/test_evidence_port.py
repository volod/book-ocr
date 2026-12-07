"""Published book evidence through the adapters that supply the standalone ontology."""

import json
import re
from dataclasses import replace
from pathlib import Path

import pytest

from book_ocr.knowledge import build_ontology
from book_ocr.recovery.document.structure.build import build_structure
from book_ocr.recovery.pipeline.runner import resume_run
from book_ocr.recovery.publication.projection.build import project_corpus
from book_ocr.recovery.publication.vault.build import RenderOptions, build_vault
from book_ocr.recovery.recognition.engines.protocol import EngineRead, EngineRequest
from book_ocr.recovery.resolve.io import decisions_path
from book_ocr.recovery.review.build import build_review_queue
from book_ocr.recovery.review.worksheet.session import DecisionRequest, QueueWorksheet
from book_ocr.testing import ontology_pages as planted


def test_a_low_confidence_glossary_block_cannot_ground_a_concept(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    original = planted.OntologyPlant.read

    def uncertain(engine: planted.OntologyPlant, request: EngineRequest, stage: str) -> EngineRead:
        result = original(engine, request, stage)
        blocks = tuple(
            replace(block, confidence=0.5) if block.text.startswith("Velocity change:") else block
            for block in result.blocks
        )
        return replace(result, blocks=blocks)

    monkeypatch.setattr(planted.OntologyPlant, "read", uncertain)
    run = _run(tmp_path)
    build_structure(run)
    queue, _ = build_review_queue(run)
    assert any(
        row.reason == "low-confidence" and row.raw_text.startswith("Velocity change:")
        for row in queue.entries
    )
    record = build_ontology(run)
    assert "velocity change" not in {concept.key for concept in record.concepts}
    assert any(
        row.label == "Velocity change" and row.reason == "unresolved-text"
        for row in record.proposals
    )


def test_printed_typo_and_bound_errata_remain_separately_citable(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    printed = "A sun sensor is a type of att1tude sensor."
    amendment = "On page 1, read attitude sensor in the sentence about sun sensors."
    pages = planted.layout()
    chapter = pages[1]
    pages[1] = (*chapter[:7], (*chapter[7][:-1], printed), *chapter[8:])
    index = pages[4]
    pages[4] = (index[0], (*index[1][:-1], "attitude sensor, 1\n" + planted.INDEX), index[2])
    pages[7] = (
        ("heading", 40.0, 110.0, 860.0, 150.0, "Errata"),
        ("body", 40.0, 180.0, 860.0, 230.0, amendment),
        (*chapter[-1][:-1], "7"),
    )
    monkeypatch.setattr(planted, "PAGES", len(pages))
    monkeypatch.setattr(planted, "layout", lambda: pages)
    run = _run(tmp_path)
    build_structure(run)
    queue, _ = build_review_queue(run, cross_check=True)
    typo = next(row for row in queue.recognition if row.observed == "att1tude sensor")
    sample = tmp_path / "sample.txt"
    sample.write_text(typo.entry_id + "\n", encoding="ascii")
    worksheet = QueueWorksheet(run, sample, recognition_only=True)
    state = worksheet.state()
    worksheet.save(
        DecisionRequest(entry_id=typo.entry_id, revision=state["revision"], action="reject-flag")
    )
    resume_run(run, registry=planted.ontology_registry())
    queue, _ = build_review_queue(run, cross_check=True)
    assert next(row.verdict for row in queue.recognition if row.entry_id == typo.entry_id) == (
        "rejected"
    )
    assert not decisions_path(run).exists()
    record = build_ontology(run)
    sun = next(concept for concept in record.concepts if concept.key == "sun sensor")
    attitude = next(concept for concept in record.concepts if concept.key == "attitude sensor")
    assert not any(
        (edge.subject, edge.object) == (sun.concept_id, attitude.concept_id)
        for edge in record.relationships
    )

    corpus = tmp_path / "corpus"
    project_corpus(run, corpus, "local-only", language="en")
    vault = build_vault(run, RenderOptions(output=tmp_path / "vault"))
    original_note, original_page = _published_location(corpus, vault, printed)
    assert original_page == 1
    errata_note, errata_page = _published_location(corpus, vault, amendment)
    assert errata_page == 7
    assert "errata" in errata_note.casefold()
    assert f"page [1]({Path(original_note).name}#^p0001)" in (vault / errata_note).read_text(
        encoding="utf-8"
    )


def _run(root: Path) -> Path:
    library = root / "library"
    library.mkdir()
    return planted.ontology_run(planted.ontology_pdf(library / "book.pdf"), root / "runs")


def _published_location(corpus: Path, vault: Path, passage: str) -> tuple[str, int]:
    (document,) = [
        path for path in corpus.glob("*.md") if passage in path.read_text(encoding="utf-8")
    ]
    start = document.read_text(encoding="utf-8").index(passage)
    sidecar = json.loads(document.with_suffix(".citations.json").read_bytes())
    ((page, block),) = [
        (row["page"], item)
        for row in sidecar["pages"]
        for item in row["blocks"]
        if item["char_start"] <= start and start + len(passage) <= item["char_end"]
    ]
    note = (vault / block["vault_file"]).read_text(encoding="utf-8")
    assert passage in re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", note)
    assert f"^{block['vault_anchor']}" in note
    return block["vault_file"], page
