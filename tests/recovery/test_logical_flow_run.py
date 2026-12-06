"""The planted flow pages through run, structure, render, project, and resume."""

import itertools
import json
import re
from pathlib import Path

from book_ocr.contracts.preprocess import PageSignals
from book_ocr.recovery.document.structure.build import build_structure
from book_ocr.recovery.pipeline.runner import resume_run
from book_ocr.recovery.preprocess.variants.records import signals_path, write_signals
from book_ocr.recovery.publication.projection.build import project_corpus
from book_ocr.recovery.publication.vault.build import RenderOptions, build_vault
from book_ocr.testing.flow_pages import PASSAGES, flow_pdf, flow_registry, flow_run
from tests.helpers.synthetic_publish import _snapshot


def _vault_text(vault: Path) -> str:
    return "\n".join(path.read_text() for path in sorted((vault / "content").glob("*.md")))


def _paragraphs(text: str) -> list[str]:
    """Paragraphs with citation links read back as the words the page printed."""
    plain = re.sub(r"(?<!!)\[([^\]]+)\]\([^)\s]+\)", r"\1", text)
    return [chunk.strip() for chunk in plain.split("\n\n")]


def test_planted_flow_reads_as_one_document(tmp_path: Path) -> None:
    library = tmp_path / "library"
    library.mkdir()
    pdf = flow_pdf(library / "planted.pdf")
    run = flow_run(pdf, tmp_path / "runs")
    build_structure(run)
    vault = build_vault(run, RenderOptions(output=tmp_path / "vault"))
    corpus = tmp_path / "corpus"
    project_corpus(run, corpus, "redistributable", language="en")
    text = _vault_text(vault)
    paragraphs = _paragraphs(text)
    for planted in PASSAGES.values():
        assert sum(1 for chunk in paragraphs if planted in chunk) == 1, planted
        assert planted.split(" Table")[0] in _corpus_text(corpus)
    _assert_placement(text)
    _assert_record(vault)
    _assert_citations(corpus)
    resume_run(run, pdf, flow_registry())
    again = build_vault(run, RenderOptions(output=tmp_path / "again"))
    assert _snapshot(again) == _snapshot(vault)
    corpus_again = tmp_path / "corpus-again"
    project_corpus(run, corpus_again, "redistributable", language="en")
    assert _snapshot(corpus_again) == _snapshot(corpus)


def _assert_placement(text: str) -> None:
    def at(fragment: str) -> int:
        found = text.find(fragment)
        assert found >= 0, fragment
        return found

    # Table 1-1 is printed above Gamma and cited by it: it moves after Gamma.
    assert at("Gamma passage") < at("| mass | 12 |") < at("ASIDE Keep the margin.")
    # Table 1-2 is printed on page 2 and cited on page 1: it follows Delta.
    assert at("Delta passage") < at("| load | 40 |") < at("Epsilon passage")
    # The uncited Figure 1-2 stays between the passages it was printed between.
    assert at("Gamma passage") < at("_0012_figure") < at("Delta passage")
    # The figure that interrupts Alpha follows the whole passage.
    assert at("without a break.") < at("_0002_figure") < at("Beta passage")


def _assert_record(vault: Path) -> None:
    record = json.loads((vault / "metadata" / "flow.json").read_text())
    assert record["counts"]["joins"] == {"column": 2, "interruption": 3, "page": 1}
    assert record["counts"]["moved"] == {"table": 2}
    assert record["counts"]["flags"] == {"join-unclear": 1}
    theta = next(item for item in record["items"] if item["joins"] == ["column", "page"])
    assert [fragment["pdf_page"] for fragment in theta["fragments"]] == [2, 2, 3]
    assert all(fragment["region"] for item in record["items"] for fragment in item["fragments"])
    (flagged,) = [item for item in record["items"] if item["flags"]]
    assert flagged["fragments"][0]["block_id"] == "p0002-b0004"
    for page in ("p0001", "p0002", "p0003"):
        assert f"^{page}" in _vault_text(vault)


def _corpus_text(corpus: Path) -> str:
    return "\n".join(path.read_text() for path in sorted(corpus.glob("book-*.md")))


def _assert_citations(corpus: Path) -> None:
    for doc in sorted(corpus.glob("book-*.md")):
        _assert_partition(doc)
    theta = PASSAGES["theta"]
    owner = next(doc for doc in sorted(corpus.glob("book-*.md")) if theta in doc.read_text())
    cited = json.loads(owner.with_suffix(".citations.json").read_text())["pages"]
    start = owner.read_text().index(theta)
    touched = {
        page["page"]
        for page in cited
        if page["char_start"] < start + len(theta) and page["char_end"] > start
    }
    assert touched == {2, 3}


def _assert_partition(doc: Path) -> None:
    """Page spans cover every character, and every cited fragment keeps its region."""
    text = doc.read_text()
    pages = json.loads(doc.with_suffix(".citations.json").read_text())["pages"]
    spans = sorted((page["char_start"], page["char_end"]) for page in pages)
    assert spans[0][0] == 0 and spans[-1][1] == len(text)
    assert all(left[1] == right[0] for left, right in itertools.pairwise(spans))
    assert all(block["region"] is not None for page in pages for block in page["blocks"])


def test_a_turned_page_keeps_its_engine_order(tmp_path: Path) -> None:
    library = tmp_path / "library"
    library.mkdir()
    run = flow_run(flow_pdf(library / "planted.pdf"), tmp_path / "runs")
    build_structure(run)
    signals = PageSignals(
        schema_id="book-ocr.page-signals",
        schema_version="1.0.0",
        kind="book-ocr-page-signals",
        page_id="p0002",
        pdf_page=2,
        width=900,
        height=1200,
        skew_deg=0.0,
        line_curvature_px=0.0,
        background_unevenness=0.0,
        contrast=1.0,
        blur=0.0,
        noise=0.0,
        gutter_side="none",
        gutter_width_px=0,
        orientation_deg=180,
    )
    write_signals(signals_path(run / "pages" / "p0002"), signals)
    vault = build_vault(run, RenderOptions(output=tmp_path / "vault"))
    record = json.loads((vault / "metadata" / "flow.json").read_text())
    assert record["counts"]["joins"] == {"column": 1, "interruption": 2}
    for item in record["items"]:
        if item["joins"]:
            assert all(fragment["pdf_page"] != 2 for fragment in item["fragments"])
    moved = [item for item in record["items"] if item["moved"]]
    assert [item["fragments"][0]["pdf_page"] for item in moved] == [1]
