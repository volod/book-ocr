"""Obsidian profile acceptance over a planted vault with reviewed taxonomy mappings."""

import json
import re
from pathlib import Path

import pytest
import yaml
from kn_ontology.contracts.ontology import BookOntology
from kn_ontology.layout import MAPPINGS_RELATIVE, ONTOLOGY_RELATIVE
from kn_ontology.ontology.terms import relationship_id
from kn_ontology.vault.metadata import (
    CLASS_DIR,
    ENTITY_DIR,
    MAPPING_REVIEW,
    NATIVE_HUB,
    PROPERTY_DIR,
    TAG_DICTIONARY,
    TURTLE_PATH,
    OntologyProfile,
    concept_paths,
)
from kn_ontology.vault.notes import CONCEPTS_HUB
from kn_ontology.vault.tags import tag_ontology
from kn_ontology.vault.taxonomy import VaultTaxonomy
from kn_ontology.vault.validate.tags import dictionary_tags
from rdflib import DCTERMS, RDF, SKOS, Graph, Literal, URIRef
from typer.testing import CliRunner

from book_ocr.cli import book_app
from book_ocr.knowledge import align_taxonomy, build_knowledge_graph, build_ontology, skos_turtle
from book_ocr.knowledge.taxonomy.decisions import save_mapping_decision
from book_ocr.knowledge.vault.conventions import BOOK_VAULT
from book_ocr.recovery.identity.record import read_identity
from book_ocr.recovery.pipeline.runner import resume_run
from book_ocr.recovery.publication.validate import validate_book
from book_ocr.recovery.publication.vault.build import RenderOptions, build_vault
from book_ocr.recovery.review.lock import review_lock
from book_ocr.testing import ontology_pages as planted
from book_ocr.testing.taxonomy_scheme import ROOT, planted_schemes
from tests.helpers.synthetic_publish import _snapshot


@pytest.fixture(scope="module")
def profile_run(planted_run: Path, tmp_path_factory: pytest.TempPathFactory) -> Path:
    schemes = planted_schemes(tmp_path_factory.mktemp("profile-schemes"))
    alignment = align_taxonomy(planted_run, schemes)
    with review_lock(planted_run):
        for row in alignment.mappings:
            if row.kind == "exactMatch" and row.reference_id in {ROOT + "geo", "direct"}:
                save_mapping_decision(planted_run, row.mapping_id, "accepted")
            if row.kind == "exactMatch" and row.reference_id == ROOT + "perigee":
                save_mapping_decision(planted_run, row.mapping_id, "rejected")
    return planted_run


@pytest.fixture(scope="module")
def plain_vault(profile_run: Path, tmp_path_factory: pytest.TempPathFactory) -> Path:
    return build_vault(profile_run, RenderOptions(output=tmp_path_factory.mktemp("plain") / "book"))


def _render(run: Path, output: Path, profile: OntologyProfile) -> Path:
    result = CliRunner().invoke(
        book_app, ["render", str(run), "--output", str(output), "--ontology-profile", profile]
    )
    assert result.exit_code == 0, result.output
    return output


def _props(path: Path) -> dict[str, object]:
    text = path.read_text(encoding="utf-8")
    assert text.startswith("---\n")
    return yaml.safe_load(text[4:].split("\n---\n", 1)[0])


@pytest.mark.parametrize("profile", list(OntologyProfile))
def test_profile_cli_validates_and_repeats_with_the_same_content(
    profile_run: Path, plain_vault: Path, profile: OntologyProfile, tmp_path: Path
) -> None:
    vault = _render(profile_run, tmp_path / "vault", profile)
    assert _snapshot(vault / "content") == _snapshot(plain_vault / "content")
    for member in (ONTOLOGY_RELATIVE, MAPPINGS_RELATIVE):
        assert (vault / member).read_bytes() == (plain_vault / member).read_bytes()
    _check_note_citations(vault, profile_run)
    report = validate_book(vault, write=False)
    assert report.ok, report.findings
    pdf = profile_run.parent.parent / "library" / "planted.pdf"
    resume_run(profile_run, pdf, planted.ontology_registry())
    assert _snapshot(vault) == _snapshot(_render(profile_run, tmp_path / "repeat", profile))
    assert json.loads((vault / "metadata/render.json").read_bytes())["ontology_profile"] == profile
    record = BookOntology.model_validate_json((vault / "ontology/ontology.json").read_bytes())
    paths = concept_paths(record.concepts, BOOK_VAULT)
    for concept in record.concepts:
        props = _props(vault / paths[concept.concept_id])
        assert props["bocr_concept_id"] == concept.concept_id
        links = props["evidence"]
        assert isinstance(links, list)
        for span in concept.evidence:
            assert f"[[{span.note.file.removesuffix('.md')}#^{span.note.anchor}]]" in links
            assert f"^{span.note.anchor}" in (vault / span.note.file).read_text()
    assert (vault / NATIVE_HUB).is_file()
    assert len(list((vault / "taxonomy").glob("*/index.md"))) == 3
    targets = (path for path in (vault / "taxonomy").glob("*/*.md") if path.name != "index.md")
    assert {_props(path)["reference_id"] for path in targets} == {ROOT + "geo", "direct"}
    review = (vault / MAPPING_REVIEW).read_text()
    assert all(f"- {state} " in review for state in ("accepted", "proposed", "rejected"))
    _check_profile(profile, vault, profile_run)


def _check_note_citations(vault: Path, run: Path) -> None:
    identity = read_identity(run)
    assert identity is not None
    assert not (vault / CONCEPTS_HUB).read_text().startswith("---\n")
    for note in vault.rglob("*.md"):
        if note.read_text(encoding="utf-8").startswith("---\n"):
            props = _props(note)
            assert props["citation"] == identity.citation, note
            name = props["extended_name"]
            assert isinstance(name, str) and f" In: {identity.citation}" in name, note
            if "bocr_kind" in props or "bocr_concept_id" in props:
                assert name.endswith(f" In: {identity.citation}"), note


def _check_profile(profile: OntologyProfile, vault: Path, run: Path) -> None:
    geo = vault / "concepts/geostationary-orbit.md"
    props = _props(geo)
    if profile == OntologyProfile.CORE:
        assert props["tags"] == ["bocr/kind/concept"]
        assert props["broader"] == ["[[concepts/circular-orbit]]"]
        assert "type" not in props
        assert len(props["mapped_exact"]) == 1
        assert "mapped_close" not in props
    elif profile == OntologyProfile.TAG_ONTOLOGY:
        _check_tags(vault, props)
    elif profile == OntologyProfile.OPEN_ONTOLOGIES:
        _check_open(vault, geo, run)
    else:
        _check_ontomark(vault, geo)


def _check_tags(vault: Path, props: dict[str, object]) -> None:
    assert "type" not in props
    tags = props["tags"]
    assert isinstance(tags, list)
    parent = "bocr/native/circular-orbit"
    assert tags[0] == f"{parent}/geostationary-orbit"
    dictionary = json.loads((vault / TAG_DICTIONARY).read_bytes())
    assert dictionary_tags(vault) == set(dictionary)
    assert dictionary[tags[0]]["broader"] == [parent]
    assert dictionary[tags[0]]["related"] == ["bocr/native/low-earth-orbit"]
    assert dictionary[tags[1]]["facet"] == "taxonomy"
    assert dictionary["bocr/native/dry-mass"]["description"] == "Dry mass"


def _check_open(vault: Path, geo: Path, run: Path) -> None:
    assert _props(geo)["type"] == f"[[{CLASS_DIR}/Concept]]"
    assert "broader:: [[concepts/circular-orbit]]" in geo.read_text()
    assert "exactMatch:: [[taxonomy/" in geo.read_text()
    assert "mapped_exact" not in _props(geo)
    assert (vault / CLASS_DIR / "Concept.md").is_file()
    turtle = (vault / TURTLE_PATH).read_bytes()
    identity = read_identity(run)
    assert identity is not None
    assert turtle == skos_turtle(build_knowledge_graph(run), citation=identity.citation).encode(
        "ascii"
    )
    rdf = Graph().parse(data=turtle, format="turtle")
    (scheme,) = rdf.subjects(RDF.type, SKOS.ConceptScheme)
    assert set(rdf.objects(scheme, DCTERMS.bibliographicCitation)) == {Literal(identity.citation)}
    assert set(rdf.objects(None, SKOS.exactMatch)) == {
        URIRef(ROOT + "geo"),
        URIRef("urn:book-ocr:ontology:reference:sensors:direct"),
    }
    assert Literal("\u03bb") in set(rdf.objects(None, SKOS.notation))


def _check_ontomark(vault: Path, geo: Path) -> None:
    props = _props(geo)
    assert props["type"] == "class"
    assert props["subclass-of"] == ["[[concepts/circular-orbit]]"]
    assert 'subclass-of: ["[[concepts/circular-orbit]]"]' in geo.read_text()
    sensor = _props(vault / "concepts/sun-sensor.md")
    assert sensor["subclass-of"] == []
    assert sensor["index_heading"] == ["[[concepts/sensor]]"]
    entities = [_props(path) for path in (vault / ENTITY_DIR).glob("*.md")]
    assert {item["type"] for item in entities} == {"individual"}
    symbol = next(item for item in entities if item["aliases"] == ["\u03bb"])
    assert symbol["instance-of"] == [f"[[{CLASS_DIR}/Symbol]]"]
    assert _props(vault / PROPERTY_DIR / "related.md")["type"] == "property"


@pytest.mark.parametrize(
    ("profile", "file", "old", "replacement", "detail"),
    [
        (
            OntologyProfile.CORE,
            "concepts/dry-mass.md",
            r"evidence: .*",
            "evidence: []",
            "concept properties or evidence differ",
        ),
        (
            OntologyProfile.CORE,
            NATIVE_HUB,
            r'verification: "unverified"',
            'verification: "verified"',
            "taxonomy note properties differ",
        ),
        (
            OntologyProfile.ONTOMARK,
            "concepts/geostationary-orbit.md",
            r'"\[\[concepts/circular-orbit\]\]"',
            "[[concepts/circular-orbit]]",
            "invalid flat YAML or unquoted link values",
        ),
        (
            OntologyProfile.OPEN_ONTOLOGIES,
            "concepts/geostationary-orbit.md",
            r"broader:: .*",
            "",
            "inline relation fields differ",
        ),
        (OntologyProfile.OPEN_ONTOLOGIES, TURTLE_PATH, r"(?s).*", "<not Turtle", "SKOS Turtle"),
        (
            OntologyProfile.OPEN_ONTOLOGIES,
            TURTLE_PATH,
            r"(?m)^.* dcterms:bibliographicCitation .*\n",
            "",
            "SKOS scheme citation differs",
        ),
    ],
)
def test_profile_check_reports_damaged_metadata(
    profile_run: Path,
    tmp_path: Path,
    profile: OntologyProfile,
    file: str,
    old: str,
    replacement: str,
    detail: str,
) -> None:
    vault = _render(profile_run, tmp_path / "vault", profile)
    path = vault / file
    changed, count = re.subn(old, replacement, path.read_text(), count=1)
    assert count == 1
    path.write_text(changed)
    report = validate_book(vault)
    assert not report.ok
    assert any(row.file == file and detail in row.detail for row in report.findings)


@pytest.mark.parametrize("profile", list(OntologyProfile))
def test_profile_check_reports_changed_and_missing_citations(
    profile_run: Path, tmp_path: Path, profile: OntologyProfile
) -> None:
    vault = _render(profile_run, tmp_path / "vault", profile)
    file = "concepts/dry-mass.md"
    path = vault / file
    original = path.read_text()
    for replacement, detail in (
        ('citation: "Another book."\n', "source citation differs"),
        ("", "missing source citation"),
    ):
        changed, count = re.subn(r"(?m)^citation: .*\n", replacement, original)
        assert count == 1
        path.write_text(changed)
        report = validate_book(vault, write=False)
        assert any(
            (row.check, row.file, row.detail) == ("ontology-profile", file, detail)
            for row in report.findings
        )


@pytest.mark.parametrize("defect", ["description", "broader", "related", "cycle"])
def test_tag_dictionary_check_rejects_invalid_entries(
    profile_run: Path, tmp_path: Path, defect: str
) -> None:
    vault = _render(profile_run, tmp_path / "vault", OntologyProfile.TAG_ONTOLOGY)
    path = vault / TAG_DICTIONARY
    dictionary = json.loads(path.read_bytes())
    root = dictionary["bocr/native"]
    if defect == "description":
        root.pop(defect)
    elif defect == "cycle":
        root["broader"] = ["bocr/native/circular-orbit"]
    else:
        root[defect] = ["bocr/missing"]
    path.write_text(json.dumps(dictionary))
    report = validate_book(vault)
    assert not report.ok
    assert any(row.file == TAG_DICTIONARY for row in report.findings)


def test_tag_projection_cites_a_cycle_without_putting_it_in_the_dictionary(
    planted_run: Path, tmp_path: Path
) -> None:
    record = build_ontology(planted_run)
    original = next(row for row in record.relationships if row.kind == "broader")
    back = original.model_copy(
        update={
            "subject": original.object,
            "object": original.subject,
            "relationship_id": relationship_id(
                record.source_sha256, original.kind, original.object, original.subject
            ),
        }
    )
    record.relationships.append(back)
    taxonomy = VaultTaxonomy(None, concept_paths(record.concepts, BOOK_VAULT), BOOK_VAULT)
    _, dictionary, review = tag_ontology(record, taxonomy)
    path = tmp_path / TAG_DICTIONARY
    path.parent.mkdir()
    path.write_bytes(dictionary)
    assert dictionary_tags(tmp_path) == set(json.loads(dictionary))
    assert "# Cyclic broader links omitted" in review
    assert "[[concepts/circular-orbit]] -> [[concepts/geostationary-orbit]]" in review
    assert f"#^{back.evidence[0].note.anchor}]]" in review
    assert back in record.relationships
