"""The glossary, index, and statement readers on planted text, and the record's own refusals."""

import re

import pytest
from pydantic import ValidationError

from book_ocr.contracts.markers import marker_token
from book_ocr.contracts.ontology import BookOntology
from book_ocr.knowledge.ontology.assemble import assemble_ontology
from book_ocr.knowledge.ontology.source import BookSource, DocRole, Fragment, PageMap, SourceDoc
from book_ocr.knowledge.ontology.terms import concept_id, concept_key, singular_key
from book_ocr.recovery.publication.projection.locations import PageTarget

_SHA = "a" * 64


def _doc(text: str, role: DocRole, doc_id: str = "book-1.md") -> SourceDoc:
    """One fragment per line, each its own block on PDF page 1."""
    fragments = [
        Fragment(
            f"p0001-b{index:04d}", 1, match.start(), match.end(), "content/x.md", "p0001", False
        )
        for index, match in enumerate(re.finditer(r"[^\n]+", text))
    ]
    markers = tuple((match.start(), match.end()) for match in re.finditer(r"\{\{[^}]+\}\}", text))
    return SourceDoc(doc_id, "node", role, text, tuple(fragments), markers)


def _ontology(*docs: SourceDoc, pages: dict[str, int] | None = None) -> BookOntology:
    printed = {
        label: PageTarget(pdf, "content/x.md", f"p{pdf:04d}")
        for label, pdf in (pages or {}).items()
    }
    return assemble_ontology(BookSource(_SHA, docs, PageMap(printed)))


def _id(record: BookOntology, key: str) -> str:
    return next(concept.concept_id for concept in record.concepts if concept.key == key)


def _relations(record: BookOntology) -> set[tuple[str, str, str]]:
    keys = {concept.concept_id: concept.key for concept in record.concepts}
    return {(row.kind, keys[row.subject], keys[row.object]) for row in record.relationships}


def test_glossary_separators_senses_and_trailing_cross_references() -> None:
    glossary = _doc(
        "## Glossary\n"
        "Terms in this list are printed in bold.\n"
        "Nozzle -- The part of an engine that expands the exhaust.\n"
        "Engine \u2014 1. A machine that converts energy. 2. A software module.\n"
        "Throat: The narrowest section\n"
        "of a nozzle. Also known as nozzle throat. See also Nozzle; Engine.",
        "glossary",
    )
    record = _ontology(glossary)
    concepts = {concept.key: concept for concept in record.concepts}
    assert set(concepts) == {"nozzle", "engine#1", "engine#2", "throat"}
    assert concepts["engine#1"].definition == "A machine that converts energy."
    assert concepts["engine#2"].definition == "A software module."
    # A continuation line belongs to the entry above; the trailing sentences are not definition.
    assert concepts["throat"].definition == "The narrowest section\nof a nozzle."
    assert [alias.label for alias in concepts["throat"].aliases] == ["nozzle throat"]
    assert ("related", "nozzle", "throat") in {
        (kind, *sorted((left, right))) for kind, left, right in _relations(record)
    }
    # ``See also Engine`` cannot pick a sense.
    assert [row.reason for row in record.proposals] == ["ambiguous-term"]


def test_statements_assert_only_plain_declaratives() -> None:
    glossary = _doc(
        "Comet: A small icy body.\nPlanet: A large body that orbits a star.\n"
        "Body: A mass in space.\nCore: The centre of a body.",
        "glossary",
    )
    body = _doc(
        "A comet is not a planet. A planet may be a body. A comet is usually a body. "
        "A planet is a body that orbits a star. The core is part of a planet. "
        "If a comet is a body, the core is part of a comet.",
        "body",
        "book-2.md",
    )
    record = _ontology(glossary, body)
    assert _relations(record) == {("broader", "planet", "body"), ("part-of", "core", "planet")}


def test_statement_ends_must_be_book_terms() -> None:
    glossary = _doc(
        "Tank: A vessel for propellant.\nValve: A device that controls flow.", "glossary"
    )
    body = _doc(
        "A tank is a type of vessel. Weather is a type of noise. "
        "A feed system consists of a tank, a valve, and a pump.",
        "body",
        "book-2.md",
    )
    record = _ontology(glossary, body)
    # The feed system is never defined, so none of its parts is accepted.
    assert _relations(record) == set()
    reasons = sorted(
        (row.reason, row.object_label or row.subject_label) for row in record.proposals
    )
    assert ("ungrounded-endpoint", "vessel") in reasons
    assert sum(reason == "ungrounded-endpoint" for reason, _label in reasons) == 3
    assert not any("Weather" in row.label for row in record.proposals)


def test_index_see_lines_sub_entries_and_locators() -> None:
    index = _doc(
        "## Index\n"
        "booster, 4, 7-9\n"
        "  solid booster, 8\n"
        "  staging of, 9\n"
        "SRB, see solid booster\n"
        "solid booster, 8. See also booster\n"
        "p{{book-ocr-marker:unresolved:p0001-b0009:1-2}}ump, 3\n"
        "{{book-ocr-marker:unresolved:p0001-b0010:0-1}}alve, 5",
        "index",
    )
    record = _ontology(index, pages={"4": 14, "7": 17, "8": 18, "9": 19})
    concepts = {concept.key: concept for concept in record.concepts}
    assert set(concepts) == {"booster", "solid booster"}
    booster = concepts["booster"]
    assert [(row.printed, row.pdf_page, row.subentry) for row in booster.locators] == [
        ("4", 14, ""),
        ("7", 17, ""),
        ("8", 18, ""),
        ("9", 19, ""),
        ("8", 18, "solid booster"),
        ("9", 19, "staging of"),
    ]
    assert [alias.label for alias in concepts["solid booster"].aliases] == ["SRB"]
    first, second = sorted(("booster", "solid booster"), key=lambda key: concepts[key].concept_id)
    assert _relations(record) == {
        ("index-subentry", "solid booster", "booster"),
        ("related", first, second),
    }
    # A heading with an open span is proposed; a line that opens with one is not an index line.
    (unread,) = record.proposals
    assert unread.kind == "concept" and unread.reason == "unresolved-text"
    assert unread.label.startswith("p{{book-ocr-marker:")


def test_an_alias_another_concept_owns_stays_in_review() -> None:
    glossary = _doc(
        "Mass flow (MF): The propellant mass per second.\n"
        "Mission file: The plan of a flight. Also called MF.\n"
        "Rate: A quantity per unit time.\nTempo: See Rate.\nPace: See Rate.",
        "glossary",
    )
    record = _ontology(glossary)
    labels = {alias.label for concept in record.concepts for alias in concept.aliases}
    assert labels == {"Tempo", "Pace"}
    assert {row.reason for row in record.proposals} == {"ambiguous-alias"}
    assert len(record.proposals) == 2


def test_a_marker_on_a_block_taints_the_whole_entry() -> None:
    """A low-confidence block is tainted as a whole, not only where its token sits."""
    lead = marker_token("low-confidence", "p0001-b0000", 0, 0)
    text = f"{lead} Apsis: Either extreme point of an orbit."
    fragment = Fragment("p0001-b0000", 1, 0, len(text), "content/x.md", "p0001", True)
    record = _ontology(SourceDoc("book-1.md", "node", "glossary", text, (fragment,), ()))
    assert record.concepts == []
    assert [(row.kind, row.reason) for row in record.proposals] == [("concept", "unresolved-text")]


def test_keys_ids_and_record_refusals() -> None:
    assert concept_key(" Low\u2013Earth  Orbit. ") == "low-earth orbit"
    assert singular_key("thrusters") == "thruster" and singular_key("gas") is None
    assert concept_id(_SHA, "orbit") == concept_id(_SHA, "orbit") != concept_id("b" * 64, "orbit")
    record = _ontology(_doc("Tank: A vessel.\nValve: A device.", "glossary"))
    payload = record.model_dump(mode="json")
    payload["concepts"].append(dict(payload["concepts"][0]))
    with pytest.raises(ValidationError, match="unique"):
        BookOntology.model_validate(payload)
    payload = record.model_dump(mode="json")
    payload["relationships"] = [
        {
            "relationship_id": "r-" + "0" * 16,
            "kind": "related",
            "basis": "asserted",
            "subject": payload["concepts"][0]["concept_id"],
            "object": "c-" + "f" * 16,
            "method": "glossary-see-also",
            "evidence": payload["concepts"][0]["evidence"],
        }
    ]
    with pytest.raises(ValidationError, match="does not hold"):
        BookOntology.model_validate(payload)


def test_an_index_without_indent_reads_its_levels_from_case_and_order() -> None:
    """The shapes a layout engine left in a real index: no indent, glued pages, wraps."""
    index = _doc(
        "## Index\n"
        "Earth coverage ....237-238, 240\n"
        "analysis of ....242\n"
        "Figures of Merit for ....247\n"
        "Geosynchronous orbits ....248\n"
        "Earth observations\n"
        "typical times for ....260\n"
        "Earth sensors (See Attitude sensors) ....570\n"
        "angular radius (See Angular radius, of the Earth)\n"
        "Eclipse (See also Earth coverage; Orbits, frozen) ....154, 169\n"
        "Variable Specific Impulse Magnetoplasma (VAS-\n"
        "Mission Dress Rehearsal (MDR) 870-871\n"
        "Moment of Inertia definition of ....566\n"
        "effect on ADCS ....586\n"
        "Stray line of noise",
        "index",
    )
    record = _ontology(index, pages={"237": 254, "260": 277})
    concepts = {concept.label: concept for concept in record.concepts}
    # Capitalized sub-entries out of alphabetical order stay under their heading.
    assert set(concepts) == {"Earth coverage", "Earth observations", "Earth sensors", "Eclipse"}
    coverage = concepts["Earth coverage"]
    assert [(row.printed, row.subentry) for row in coverage.locators] == [
        ("237", ""),
        ("238", ""),
        ("240", ""),
        ("242", "analysis of"),
        ("247", "Figures of Merit for"),
        ("248", "Geosynchronous orbits"),
    ]
    assert concepts["Eclipse"].locators[0].printed == "154"
    assert [row.subentry for row in concepts["Earth observations"].locators] == [
        "typical times for"
    ]
    # ``Eclipse`` relates to Earth coverage; ``Orbits, frozen`` is one target the book never heads.
    pair = sorted(("earth coverage", "eclipse"), key=lambda key: _id(record, key))
    assert _relations(record) == {("related", pair[0], pair[1])}
    # A heading a layout engine glued to its first sub-entry names no term, and keeps its own.
    assert not any(label.startswith("Moment") for label in concepts)
    assert "586" not in [row.printed for row in concepts["Eclipse"].locators]
    labels = {(row.reason, row.object_label) for row in record.proposals}
    assert ("ungrounded-endpoint", "Orbits, frozen") in labels
    assert ("ungrounded-endpoint", "Angular radius, of the Earth") in labels
