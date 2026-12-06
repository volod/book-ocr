"""Gold mapping types, checksum pinning, and reviewer-only publication through resume."""

import json
from pathlib import Path
from typing import Any

import pytest
from typer.testing import CliRunner

from book_ocr.cli import book_app
from book_ocr.contracts.catalog import read_current
from book_ocr.knowledge import align_taxonomy, build_ontology
from book_ocr.knowledge.apparatus.read import apparatus_claims
from book_ocr.knowledge.candidates.config import CandidateConfig
from book_ocr.knowledge.core.candidates.extract import collect_candidates
from book_ocr.knowledge.core.contracts.taxonomy import BookTaxonomyMappings, TaxonomyMapping
from book_ocr.knowledge.core.layout import MAPPINGS_RELATIVE
from book_ocr.knowledge.core.taxonomy.input import load_scheme, read_scheme_input
from book_ocr.knowledge.core.taxonomy.terms import BookTerms
from book_ocr.knowledge.ontology.build import load_source
from book_ocr.knowledge.taxonomy.build import taxonomy_inputs_path
from book_ocr.recovery.pipeline.runner import resume_run
from book_ocr.recovery.publication.validate import validate_book
from book_ocr.recovery.publication.vault.build import RenderOptions, build_vault
from book_ocr.recovery.publication.vault.constants import SECTION_CHAR_CAP
from book_ocr.recovery.resolve.constants import OVERLAY_FILENAME, RESOLVED_FILENAME
from book_ocr.recovery.resolve.io import decisions_path
from book_ocr.recovery.review.build import build_review_queue
from book_ocr.recovery.review.freshness import StaleQueue
from book_ocr.recovery.review.io import queue_path
from book_ocr.recovery.review.worksheet import server
from book_ocr.recovery.review.worksheet.session import QueueWorksheet
from book_ocr.testing import ontology_pages
from book_ocr.testing.taxonomy_scheme import ROOT, manifest, planted_schemes
from tests.helpers.worksheet_http import worksheet_request

_GOLD = {
    ("Apogee", "perigee", "relatedMatch"),
    ("Circular orbit", "geo", "narrowMatch"),
    ("Geostationary orbit", "geo", "exactMatch"),
    ("Low Earth orbit", "geo", "relatedMatch"),
    ("Perigee", "perigee", "exactMatch"),
    ("sensor", "sensor", "exactMatch"),
    ("Sun sensor", "sensor", "broadMatch"),
    ("Thruster", "thruster", "closeMatch"),
    ("Velocity change", "change", "closeMatch"),
}


def _row(record: BookTaxonomyMappings, scheme_id: str, target: str) -> TaxonomyMapping:
    return next(
        item
        for item in record.mappings
        if item.scheme_id == scheme_id and item.reference_id == target
    )


def test_planted_gold_and_provenance(planted_run: Path, tmp_path: Path) -> None:
    manifests = planted_schemes(tmp_path)
    before = build_ontology(planted_run)
    args = [arg for path in manifests for arg in ("--scheme", str(path))]
    result = CliRunner().invoke(book_app, ["align-taxonomy", str(planted_run), *args])
    assert result.exit_code == 0, result.output
    path = planted_run / MAPPINGS_RELATIVE
    record = read_current(json.loads(path.read_bytes()))
    assert isinstance(record, BookTaxonomyMappings)
    assert {item.scheme_id: item.verification for item in record.schemes} == {
        ROOT + "main": "verified",
        "sensors": "unverified",
    }
    assert {
        (item.book_label, item.reference_id.removeprefix(ROOT), item.kind)
        for item in record.mappings
        if item.scheme_id == ROOT + "main"
    } == _GOLD
    assert all(item.state == "proposed" for item in record.mappings)
    assert all(
        item.book_label not in {"Feed line", "Dry mass", "Spacecraft"} for item in record.mappings
    )
    assert build_ontology(planted_run) == before

    turtle = load_scheme(read_scheme_input(manifests[0]), tmp_path)
    assert turtle.concepts[ROOT + "thruster"].broader == (ROOT + "sensor",)
    assert turtle.concepts[ROOT + "perigee"].broader == (ROOT + "geo",)

    _check_context(record)
    assert len({item.mapping_id for item in record.mappings}) == len(record.mappings)
    _check_citations(planted_run, record)

    output = tmp_path / "alternate.json"
    result = CliRunner().invoke(
        book_app, ["align-taxonomy", str(planted_run), "--out", str(output)]
    )
    assert result.exit_code == 0, result.output
    assert output.read_bytes() == path.read_bytes()


def _check_context(record: BookTaxonomyMappings) -> None:
    contextual = _row(record, "sensors", "sun")
    assert contextual.kind == "closeMatch"
    assert contextual.method == "qualified-label+broader-context"
    assert (contextual.book_context.casefold(), contextual.reference_context) == (
        "sensor",
        "Sensor",
    )
    direct = _row(record, "sensors", "direct")
    assert direct.kind == "exactMatch"
    assert direct.score > contextual.score
    assert direct.score == 1.0


def _check_citations(run: Path, record: BookTaxonomyMappings) -> None:
    source = load_source(run, SECTION_CHAR_CAP, None, None)
    docs = {doc.doc_id: doc for doc in source.docs}
    for item in record.mappings:
        for span in item.evidence:
            assert span in docs[span.doc_id].resolved(
                span.char_start, span.char_end, span.role, span.method
            )


def test_book_expansion_has_printed_support_and_excludes_ambiguous_acronyms(
    planted_run: Path,
) -> None:
    source = load_source(planted_run, SECTION_CHAR_CAP, None, None)
    candidates = collect_candidates(
        source, CandidateConfig(enabled_types=["acronym"]), apparatus_claims(source)
    )
    terms = BookTerms(source, candidates)
    expanded = next(form for form in terms.forms("DPI") if form.expansion)
    assert expanded.key == "detector pulse integrator"
    assert [terms.text(row) for row in expanded.expansion] == ["DPI", "Detector Pulse Integrator"]
    assert not any(form.expansion for form in terms.forms("ACS"))


def test_worksheet_accept_reject_and_republication(planted_run: Path, tmp_path: Path) -> None:
    before = _recognition_bytes(planted_run)
    alignment = align_taxonomy(planted_run, planted_schemes(tmp_path))
    build_review_queue(planted_run)
    identifiers = _decide_pair(planted_run, alignment, tmp_path)

    first = align_taxonomy(planted_run)
    original = (planted_run / MAPPINGS_RELATIVE).read_bytes()
    assert {item.mapping_id: item.state for item in first.mappings if item.state != "proposed"} == {
        identifiers[0]: "accepted",
        identifiers[1]: "rejected",
    }
    config = tmp_path / "candidate-types.yaml"
    config.write_text("enabled_types: [symbol]\n", encoding="ascii")
    vault = build_vault(
        planted_run, RenderOptions(output=tmp_path / "vault", candidate_config=config)
    )
    assert (vault / MAPPINGS_RELATIVE).read_bytes() == original
    assert (
        "## Reference taxonomy mappings"
        in (vault / "concepts" / "geostationary-orbit.md").read_text()
    )
    assert "## Reference taxonomy mappings" not in (vault / "concepts" / "thruster.md").read_text()
    report = validate_book(vault, planted_run)
    assert report.ok, report.findings

    resume_run(planted_run, registry=ontology_pages.ontology_registry())
    build_review_queue(planted_run)
    assert align_taxonomy(planted_run) == first
    assert (planted_run / MAPPINGS_RELATIVE).read_bytes() == original
    assert (
        build_vault(planted_run, RenderOptions(output=vault)) / MAPPINGS_RELATIVE
    ).read_bytes() == original
    assert (
        QueueWorksheet(planted_run, tmp_path / "selected", taxonomy_only=True).state()["pending"]
        == 0
    )
    assert _recognition_bytes(planted_run) == before


def _decide_pair(run: Path, record: BookTaxonomyMappings, folder: Path) -> tuple[str, str]:
    accepted = next(
        item
        for item in record.mappings
        if item.reference_id == ROOT + "geo" and item.kind == "exactMatch"
    )
    rejected = _row(record, ROOT + "main", ROOT + "thruster")
    sample = folder / "selected"
    sample.write_text(f"{accepted.mapping_id}\n{rejected.mapping_id}\n", encoding="ascii")
    worksheet = QueueWorksheet(run, sample, taxonomy_only=True)

    for action in ("accept-mapping", "reject-mapping"):
        state = worksheet.state()
        assert state["pending"] in (1, 2)
        entry: Any = state["entry"]
        assert entry["crop_url"] and worksheet.crop(state["position"]).startswith(b"\x89PNG")
        code, _, body = _http(worksheet, "GET", entry["page_url"] + "?evidence=0")
        assert code == 200 and body.startswith(b"%PDF")
        decision = {"entry_id": entry["entry_id"], "revision": state["revision"]}
        code, _, _ = _http(worksheet, "POST", "/api/decision", {**decision, "action": "accept-raw"})
        assert code == 400
        code, _, _ = _http(worksheet, "POST", "/api/decision", {**decision, "action": action})
        assert code == 200
    assert worksheet.state()["pending"] == 0
    return accepted.mapping_id, rejected.mapping_id


def _http(
    worksheet: QueueWorksheet, method: str, path: str, body: object = None
) -> tuple[int, bytes, bytes]:
    return worksheet_request(server.QueueHandler, {"worksheet": worksheet}, method, path, body)


def _recognition_bytes(run: Path) -> dict[Path, bytes]:
    files = {
        path
        for name in ("blocks.json", OVERLAY_FILENAME, RESOLVED_FILENAME)
        for path in (run / "pages").glob(f"*/{name}")
    }
    assert files
    path = decisions_path(run)
    assert not path.exists()
    return {path: path.read_bytes() for path in sorted(files)}


def test_checksum_change_preserves_existing_publication(planted_run: Path, tmp_path: Path) -> None:
    turtle, table = planted_schemes(tmp_path)
    align_taxonomy(planted_run, [turtle, table])
    build_review_queue(planted_run)
    worksheet = QueueWorksheet(planted_run, taxonomy_only=True)
    pinned = taxonomy_inputs_path(planted_run).read_bytes()
    alignment = (planted_run / MAPPINGS_RELATIVE).read_bytes()
    path = turtle.with_suffix(".ttl")
    path.write_bytes(path.read_bytes() + b"\n# changed bytes\n")
    result = CliRunner().invoke(book_app, ["align-taxonomy", str(planted_run)])
    assert result.exit_code == 2
    assert "taxonomy checksum mismatch" in result.output
    with pytest.raises(StaleQueue):
        worksheet.state()
    with pytest.raises(ValueError, match="checksum mismatch"):
        build_review_queue(planted_run)
    assert queue_path(planted_run).is_file()
    assert taxonomy_inputs_path(planted_run).read_bytes() == pinned
    assert (planted_run / MAPPINGS_RELATIVE).read_bytes() == alignment

    # Repinning the changed bytes is allowed. The old verdicts cannot match the new evidence ID.
    changed = align_taxonomy(planted_run, [manifest(path, ROOT + "main"), table])
    previous = BookTaxonomyMappings.model_validate_json(alignment)
    assert {
        item.mapping_id for item in changed.mappings if item.scheme_id == ROOT + "main"
    }.isdisjoint(item.mapping_id for item in previous.mappings)


def test_csv_and_turtle_refuse_invalid_metadata(tmp_path: Path) -> None:
    turtle, table = planted_schemes(tmp_path)
    with pytest.raises(ValueError, match="verification conflicts"):
        load_scheme(
            read_scheme_input(
                manifest(turtle.with_suffix(".ttl"), ROOT + "main", verification="unverified")
            ),
            tmp_path,
        )
    path = table.with_suffix(".csv")
    path.write_text("id,pref_label,alt_labels,broader\ns,Sensor,,missing\n", encoding="ascii")
    with pytest.raises(ValueError, match="invalid broader"):
        load_scheme(read_scheme_input(manifest(path, "sensors")), tmp_path)


def test_only_the_kn_iri_supplies_verification(tmp_path: Path) -> None:
    from book_ocr.knowledge.core.contracts.vocabulary import KN_SEMANTIC_NAMESPACE
    from book_ocr.testing.taxonomy_scheme import TURTLE

    turtle = tmp_path / "foreign-vocabulary.ttl"
    turtle.write_text(
        TURTLE.replace(KN_SEMANTIC_NAMESPACE, "urn:unrelated#semantic/"), encoding="ascii"
    )
    spec = read_scheme_input(manifest(turtle, ROOT + "main"))
    assert load_scheme(spec, tmp_path).metadata.verification == "unverified"
