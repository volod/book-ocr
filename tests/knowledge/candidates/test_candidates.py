"""Gold, evidence, and repeat publication of the planted term inventory."""

import json
from pathlib import Path

import pytest
from kn_ontology.candidates.extract import collect_candidates
from kn_ontology.contracts.evidence import EvidenceSpan
from kn_ontology.contracts.term_candidates import BookTermCandidates, TermType
from kn_ontology.layout import CANDIDATES_RELATIVE
from kn_ontology.ontology.terms import concept_key
from kn_ontology.vault.notes import CANDIDATES_NOTE, CONCEPTS_HUB
from typer.testing import CliRunner

from book_ocr.cli import book_app
from book_ocr.contracts.catalog import read_current
from book_ocr.contracts.markers import MARKER
from book_ocr.knowledge import (
    CandidateConfig,
    build_ontology,
    build_term_candidates,
    term_candidates_json,
)
from book_ocr.knowledge.apparatus.read import apparatus_claims
from book_ocr.knowledge.ontology.build import load_source
from book_ocr.recovery.pipeline.runner import resume_run
from book_ocr.recovery.publication.projection.build import project_corpus
from book_ocr.recovery.publication.validate import validate_book
from book_ocr.recovery.publication.vault.build import RenderOptions, build_vault
from book_ocr.recovery.publication.vault.constants import SECTION_CHAR_CAP
from book_ocr.testing import ontology_pages
from tests.helpers.corpus import document_path

_CONFIG = CandidateConfig(gazetteer={"lag window": "concept"})
# Distinct labels by type, regardless of how many times or by which method a label was read.
_GOLD: dict[TermType, set[str]] = {
    "acronym": {"acs", "dpi", "geo", "leo", "pta", "svr"},
    "concept": {
        "apogee",
        "attitude sensor",
        "bus",
        "circular orbit",
        "clarke orbit",
        "delta-v",
        "detector pulse integrator",
        "dry mass",
        "feed line",
        "fuel margin",
        "geostationary orbit",
        "hohmann transfer",
        "lag window",
        "low earth orbit",
        "mission load",
        "orbit",
        "orbits and systems",
        "payload",
        "perigee",
        "propellant tank",
        "pulse timing array",
        "sensor",
        "spacecraft",
        "sun sensor",
        "sun vector receiver",
        "thruster",
        "velocity change",
    },
    "mission": {"aurora mission"},
    "organization": {"heliograph bureau"},
    "parameter": {"q"},
    "spacecraft": {"pioneer orbiter"},
    "standard": {"iso 98765"},
    "symbol": {"m", "n_p", "q", "\u03bb"},
    "system": {
        "active cooling system",
        "attitude control system",
        "propulsion system",
        "tether guidance system",
    },
    "unit": {"kg", "m/s", "Pa"},
}


def _labels(record: BookTermCandidates, kind: TermType) -> set[str]:
    return {
        row.label if kind in ("symbol", "unit", "parameter") else concept_key(row.label)
        for row in record.candidates
        if row.term_type == kind
    }


def test_candidate_precision_and_recall_by_type(planted_run: Path) -> None:
    record = build_term_candidates(planted_run, config=_CONFIG)
    assert set(record.enabled_types) == set(_GOLD)
    for kind, gold in _GOLD.items():
        found = _labels(record, kind)
        true = len(found & gold)
        precision = true / len(found) if found else 0.0
        recall = true / len(gold)
        print(
            f"{kind}: TP={true} FP={len(found - gold)} FN={len(gold - found)} "
            f"precision={precision:.3f} recall={recall:.3f}"
        )
        assert found == gold, kind


def test_methods_and_evidence_match_corpus_and_vault(planted_run: Path, tmp_path: Path) -> None:
    record = build_term_candidates(planted_run, config=_CONFIG)
    corpus = tmp_path / "corpus"
    project_corpus(planted_run, corpus, "local-only", language="en")
    assert {
        "glossary-entry",
        "glossary-parenthetical",
        "index-line",
        "index-see",
        "index-see-also",
        "index-sub-entry",
        "acronym-list",
        "symbol-list",
        "heading",
        "defined-as",
        "where-definition",
        "parenthetical-acronym",
        "gazetteer",
        "printed-measure",
        "standard-identifier",
        "named-entity-pattern",
    } <= {row.evidence.method for row in record.candidates}
    docs = {row.evidence.doc_id for row in record.candidates}
    texts = {doc: document_path(corpus, doc).read_text(encoding="utf-8") for doc in docs}
    pages = {
        doc: json.loads(document_path(corpus, doc).with_suffix(".citations.json").read_bytes())[
            "pages"
        ]
        for doc in docs
    }
    for row in record.candidates:
        evidence = row.evidence
        assert row.label == texts[evidence.doc_id][evidence.char_start : evidence.char_end]
        for cited in [evidence, *row.support]:
            _validate_span(texts[cited.doc_id], pages[cited.doc_id], cited)
    expansion = next(row for row in record.candidates if row.label == "PTA")
    (support,) = expansion.support
    assert texts[support.doc_id][support.char_start : support.char_end] == "Pulse Timing Array"
    dry_mass = next(row for row in record.candidates if row.label == "Dry mass")
    assert not dry_mass.support


def _validate_span(text: str, pages: list, span: EvidenceSpan) -> None:
    (block,) = (
        block
        for page in pages
        if page["page"] == span.page_number
        for block in page["blocks"]
        if block["block_id"] == span.page.block_id and not block["generated"]
    )
    assert block["char_start"] <= span.char_start < span.char_end <= block["char_end"]
    assert all(
        marker["char_end"] <= span.char_start or span.char_end <= marker["char_start"]
        for marker in block["markers"]
    )
    assert MARKER.search(text[span.char_start : span.char_end]) is None
    assert (block["vault_file"], block["vault_anchor"]) == (span.note.file, span.note.anchor)


def test_cli_vault_and_api_repeat_after_resume(planted_run: Path, tmp_path: Path) -> None:
    config = tmp_path / "terms.yaml"
    config.write_text("gazetteer:\n  Lag window: concept\n", encoding="ascii")
    expected = term_candidates_json(build_term_candidates(planted_run, config=_CONFIG)).encode(
        "ascii"
    )
    cli = CliRunner()
    args = ["term-candidates", str(planted_run), "--candidate-config", str(config)]
    result = cli.invoke(book_app, args)
    assert result.exit_code == 0, result.output
    artifact = planted_run / CANDIDATES_RELATIVE
    assert artifact.read_bytes() == expected
    assert isinstance(read_current(json.loads(expected)), BookTermCandidates)
    vault = build_vault(
        planted_run, RenderOptions(output=tmp_path / "vault", candidate_config=config)
    )
    assert (vault / CANDIDATES_RELATIVE).read_bytes() == expected
    note = (vault / CANDIDATES_NOTE).read_bytes()
    assert b"&#955;" in note and b"Vennick" not in note
    assert CANDIDATES_NOTE in (vault / CONCEPTS_HUB).read_text()
    report = validate_book(vault, planted_run)
    assert report.ok, report.findings
    pdf = planted_run.parent.parent / "library" / "planted.pdf"
    resume_run(planted_run, pdf, ontology_pages.ontology_registry())
    stamp = artifact.stat().st_mtime_ns
    result = cli.invoke(book_app, args)
    assert result.exit_code == 0, result.output
    assert artifact.read_bytes() == expected and artifact.stat().st_mtime_ns == stamp
    build_vault(planted_run, RenderOptions(output=vault, candidate_config=config))
    assert (vault / CANDIDATES_RELATIVE).read_bytes() == expected
    assert (vault / CANDIDATES_NOTE).read_bytes() == note


def test_proposals_do_not_change_the_accepted_ontology(planted_run: Path) -> None:
    record = build_ontology(planted_run)
    assert {concept.key for concept in record.concepts} == ontology_pages.CONCEPTS
    keys = {concept.key for concept in record.concepts}
    assert not {"vennick, mira", "fuel margin", "aurora mission", "lag window"} & keys
    assert not {"PTA", "SVR", "DPI"} & {
        alias.label for concept in record.concepts for alias in concept.aliases
    }


def _fake_proposer(text: str) -> list[tuple[int, int]]:
    assert MARKER.search(text) is None
    findings = [(-1, 5), (0, len(text) + 1)]
    for label in ("Heliograph Bureau", "Aurora Mission", "Pioneer Orbiter", "ISO 98765"):
        if (start := text.find(label)) != -1:
            findings.extend(((start, start + len(label)), (start + 1, start + len(label))))
    return findings


def test_optional_proposer_adds_no_planted_recall(planted_run: Path) -> None:
    source = load_source(planted_run, SECTION_CHAR_CAP, None, None)
    baseline = collect_candidates(source, _CONFIG, apparatus_claims(source))
    trial = collect_candidates(source, _CONFIG, apparatus_claims(source), proposer=_fake_proposer)
    assert len(trial.candidates) - len(baseline.candidates) == 4
    for kind in _GOLD:
        assert _labels(baseline, kind) == _labels(trial, kind) == _GOLD[kind]


@pytest.mark.parametrize(
    "raw", ["enabled_types: [person]", "enabled_types: [concept, concept]", "["]
)
def test_invalid_candidate_configuration_refuses_to_publish(
    raw: str, planted_run: Path, tmp_path: Path
) -> None:
    config, out = tmp_path / "terms.yaml", tmp_path / "candidates.json"
    config.write_text(raw)
    result = CliRunner().invoke(
        book_app,
        ["term-candidates", str(planted_run), "--candidate-config", str(config), "--out", str(out)],
    )
    assert result.exit_code == 2, result.output
    assert not out.exists()


def test_enabled_subset_and_exact_reference_match(planted_run: Path) -> None:
    config = CandidateConfig(enabled_types=["concept"], gazetteer={"  LAG   window ": "concept"})
    candidates = build_term_candidates(planted_run, config=config).candidates
    assert {row.term_type for row in candidates} == {"concept"}
    assert [row.label for row in candidates if row.evidence.method == "gazetteer"] == ["Lag window"]
