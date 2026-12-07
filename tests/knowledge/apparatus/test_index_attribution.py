"""Index sub-entries and locators belong to the heading the book prints them under.

The planted lines copy the shapes a layout engine left in a real index (record 0067): headings
the book orders by other rules than this reader, a heading wrapped with a hyphen, a heading the
layout engine cut off, entries whose see clause runs over several lines, and a letter heading.
"""

from kn_ontology.candidates.extract import collect_candidates
from kn_ontology.contracts.ontology import BookOntology, Concept
from kn_ontology.ontology.assemble import assemble_ontology

from book_ocr.knowledge import CandidateConfig
from book_ocr.knowledge.apparatus.read import apparatus_claims
from book_ocr.knowledge.ontology.source import BookSource
from tests.helpers.planted_source import SHA, planted_doc, planted_ontology

# Every printed page a planted line cites, each on a PDF page of its own.
_CITED = (
    *range(5, 13),
    62,
    116,
    201,
    218,
    *range(221, 224),
    503,
    530,
    577,
    199,
    376,
    377,
    412,
    413,
    *range(439, 442),
    556,
    566,
    567,
    570,
    586,
    588,
    666,
    *range(689, 693),
    804,
    805,
    872,
    903,
    981,
)
_PAGES = {str(page): page + 13 for page in _CITED}


def _concepts(record: BookOntology) -> dict[str, Concept]:
    return {concept.label: concept for concept in record.concepts}


def _locators(concept: Concept) -> list[tuple[str, str]]:
    return [(row.printed, row.subentry) for row in concept.index_locators]


def test_inverted_index_names_are_excluded_with_their_claims() -> None:
    index = planted_doc(
        "Orbits, frozen, 1\n"
        "van Vennick, Mira T., 1. See also Orbits, frozen\n"
        "O'Keel, A. N., see Orbits, frozen\n"
        "Cold sensors, 2",
        "index",
    )
    source = BookSource(SHA, (index,))
    claims = apparatus_claims(source)
    accepted = assemble_ontology(source, claims)
    assert {item.key for item in accepted.concepts} == {"cold sensors", "orbits, frozen"}
    assert all(not item.aliases for item in accepted.concepts)
    candidates = collect_candidates(source, CandidateConfig(), claims).candidates
    assert {item.label for item in candidates} == {"Cold sensors", "Orbits, frozen"}


def test_headings_the_book_orders_by_other_rules_keep_their_sub_entries() -> None:
    """No indent: levels come from case and order, and the book orders words after the first
    its own way. A heading without pages, a hyphen-wrapped heading, and a heading printed after
    the one it sorts before each keep their sub-entries and pages."""
    index = planted_doc(
        "## Index\n"
        "Atomic time ....981\n"
        "Attitude (psychological)\n"
        "role in reducing cost ....376-377\n"
        "Attitude Determination and Control Sys-\n"
        "tem (ADCS) ....412-413\n"
        "algorithms ....586\n"
        "Attitude control\n"
        "active ....567\n"
        "definition of ....566\n"
        "Attitude sensors\n"
        "star camera ....570\n"
        "Payload operations ....903\n"
        "Payload Processing Facility (PPF) ....872\n"
        "Payload, of a space mission (See also Payload operations) ....439-441\n"
        "definition of ....62\n"
        "Radiant heat\n"
        "transfer ....689-692\n"
        "Radiation effect on spacecraft structures ....666\n"
        "sensitivity of sensors ....570\n"
        "Radiation belts (See Van Allen belts)\n"
        "Radiative zone ....5",
        "index",
    )
    concepts = _concepts(planted_ontology(index, pages=_PAGES))
    assert _locators(concepts["Atomic time"]) == [("981", "")]
    assert _locators(concepts["Attitude (psychological)"]) == [
        ("376", "role in reducing cost"),
        ("377", "role in reducing cost"),
    ]
    assert _locators(concepts["Attitude Determination and Control System (ADCS)"]) == [
        ("412", ""),
        ("413", ""),
        ("586", "algorithms"),
    ]
    assert not any(label.startswith("tem") for label in concepts)
    assert _locators(concepts["Attitude control"]) == [("567", "active"), ("566", "definition of")]
    assert _locators(concepts["Payload Processing Facility (PPF)"]) == [("872", "")]
    assert _locators(concepts["Payload, of a space mission"]) == [
        ("439", ""),
        ("440", ""),
        ("441", ""),
        ("62", "definition of"),
    ]
    assert _locators(concepts["Radiant heat"]) == [
        ("689", "transfer"),
        ("690", "transfer"),
        ("691", "transfer"),
        ("692", "transfer"),
    ]
    # The layout engine glued ``Radiation`` to its first sub-entry; what follows stays with it.
    assert _locators(concepts["Radiation effect on spacecraft structures"]) == [
        ("666", ""),
        ("570", "sensitivity of sensors"),
    ]


def test_a_heading_out_of_place_keeps_its_sub_entries_and_pages_run_onto_the_next_line() -> None:
    """A layout engine moved ``Hydrogen`` below a later heading of its letter; a capitalized
    sub-entry from another letter with sub-entries of its own stays under its heading. A
    sub-entry with ``vs.`` is no sentence, and an acronym or pages on the next line finish the
    line before."""
    index = planted_doc(
        "## Index\n"
        "Attitude control\n"
        "active ....567\n"
        "Control methods\n"
        "requirements impact ....577\n"
        "Attitude sensors\n"
        "star camera ....570\n"
        "Bias\n"
        "vs. noise ....116\n"
        "Compton Gamma Ray Observatory\n"
        "(CGRO) ....10\n"
        "Hyperbolic velocity\n"
        "definition of ....201\n"
        "Hyperspectral Imaging (HSI) ....503\n"
        "Hydrogen\n"
        "characteristic exhaust velocity ....530\n"
        "Sun-synchronous Orbit\n"
        "....218, 221-223\n"
        "definition of ....222",
        "index",
    )
    concepts = _concepts(planted_ontology(index, pages=_PAGES))
    assert "Control methods" not in concepts
    assert _locators(concepts["Attitude control"]) == [
        ("567", "active"),
        ("577", "requirements impact"),
    ]
    assert _locators(concepts["Bias"]) == [("116", "vs. noise")]
    assert _locators(concepts["Compton Gamma Ray Observatory (CGRO)"]) == [("10", "")]
    assert _locators(concepts["Hyperspectral Imaging (HSI)"]) == [("503", "")]
    assert _locators(concepts["Hydrogen"]) == [("530", "characteristic exhaust velocity")]
    assert _locators(concepts["Sun-synchronous Orbit"]) == [
        ("218", ""),
        ("221", ""),
        ("222", ""),
        ("223", ""),
        ("222", "definition of"),
    ]


def test_a_letter_heading_and_a_heading_no_label_fits_end_the_heading_before_them() -> None:
    index = planted_doc(
        "## Index\n"
        "Anomaly (failure) ....5\n"
        "Anomaly (orbit parameter; See also Mean anomaly, Eccentric anomaly, True anomaly)\n"
        "equations for ....6\n"
        "Cylindrical orbit\n"
        "definition of ....556\n"
        "## D\n"
        "d'Alembert, Jean Le Rond (mathemati-\n"
        "cian)\n"
        "Traite de Dynamique ....199\n"
        "Damping\n"
        "definition of ....588\n"
        "Data rates ....6\n"
        "Debris ....7\n"
        "# Index\n"
        "of a spacecraft ....8",
        "index",
    )
    concepts = _concepts(planted_ontology(index, pages=_PAGES))
    assert _locators(concepts["Anomaly (failure)"]) == [("5", "")]
    assert _locators(concepts["Cylindrical orbit"]) == [("556", "definition of")]
    assert _locators(concepts["d'Alembert, Jean Le Rond (mathematician)"]) == [
        ("199", "Traite de Dynamique")
    ]
    # A running ``# Index`` title is no letter heading: the sub-entry after it continues.
    assert _locators(concepts["Debris"]) == [("7", ""), ("8", "of a spacecraft")]


def test_entries_printed_over_several_lines_read_as_one() -> None:
    """Indented: a hyphen before a capital stays, a see clause runs over three lines, and a
    parenthesis the layout engine never closed joins nothing."""
    index = planted_doc(
        "## Index\n"
        "Poly-Picosatellite Orbital Deployer (P-\n"
        "POD), 804-805\n"
        "Orbit types (See also Earth-Referenced Or-\n"
        "bit, Transfer Orbit,\n"
        "Parking Orbit)\n"
        "  definition of, 9\n"
        "Transfer Orbit, 10\n"
        "Variable Specific Impulse Magnetoplasma (VAS-\n"
        "  thrust of, 11\n"
        "Geostationary Operational Environmen-\n"
        "tal Satellites (GOES), 12\n"
        "  summary of bands, 5",
        "index",
    )
    record = planted_ontology(index, pages=_PAGES)
    concepts = _concepts(record)
    assert set(concepts) == {
        "Poly-Picosatellite Orbital Deployer (P-POD)",
        "Orbit types",
        "Transfer Orbit",
        "Geostationary Operational Environmental Satellites (GOES)",
    }
    assert _locators(concepts["Poly-Picosatellite Orbital Deployer (P-POD)"]) == [
        ("804", ""),
        ("805", ""),
    ]
    assert _locators(concepts["Orbit types"]) == [("9", "definition of")]
    assert _locators(concepts["Geostationary Operational Environmental Satellites (GOES)"]) == [
        ("12", ""),
        ("5", "summary of bands"),
    ]
    # The cut-off heading holds its own sub-entry, which reaches no other heading.
    assert all(
        "11" not in [row.printed for row in concept.index_locators] for concept in concepts.values()
    )
    keys = {concept.concept_id: concept.key for concept in record.concepts}
    assert [(row.kind, {keys[row.subject], keys[row.object]}) for row in record.relationships] == [
        ("related", {"orbit types", "transfer orbit"})
    ]
    ungrounded = {
        row.object_label for row in record.proposals if row.reason == "ungrounded-endpoint"
    }
    assert {"Earth-Referenced Orbit", "Parking Orbit"} <= ungrounded
