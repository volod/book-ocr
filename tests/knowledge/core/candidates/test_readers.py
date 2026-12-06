"""Candidate reader controls for text shapes and uncertainty."""

from dataclasses import replace

from book_ocr.contracts.markers import MARKER, marker_token
from book_ocr.knowledge import CandidateConfig
from book_ocr.knowledge.apparatus.read import apparatus_claims
from book_ocr.knowledge.core.candidates.extract import collect_candidates
from book_ocr.knowledge.core.contracts.evidence import NoteLocator, PageLocator
from book_ocr.knowledge.core.ontology.assemble import assemble_ontology
from book_ocr.knowledge.core.ontology.documents import DocRole, Fragment, SourceDoc
from book_ocr.knowledge.ontology.source import BookSource

_SHA = "a" * 64


def _source(text: str, role: DocRole = "body", *, tainted: bool = False) -> BookSource:
    fragment = Fragment(
        0,
        len(text),
        tainted,
        page=PageLocator(kind="page", page=1, block_id="p0001-b0000"),
        note=NoteLocator(kind="note", file="content/x.md", anchor="p0001"),
    )
    markers = tuple((match.start(), match.end()) for match in MARKER.finditer(text))
    doc = SourceDoc("sample.md", "node", role, text, (fragment,), markers)
    return BookSource(_SHA, (doc,))


def test_candidate_units_and_latex_symbols_in_lists() -> None:
    source = _source(
        r"| $\lambda$ | Wavelength | m |"
        + "\n"
        + r"$\rho$: Density [kg/m^3]."
        + "\n"
        + "N: Normal force.\nPa: pascal.",
        "symbols",
    )
    record = collect_candidates(source, CandidateConfig(), apparatus_claims(source))
    assert {(row.label, row.term_type) for row in record.candidates} == {
        (r"\lambda", "symbol"),
        (r"\rho", "symbol"),
        ("kg/m^3", "unit"),
        ("m", "unit"),
        ("N", "symbol"),
        ("Pa", "unit"),
    }


def test_markers_refuse_partial_matches_and_entire_tainted_blocks() -> None:
    marker = marker_token("unresolved", "p0001-b0000", 9, 10)
    text = f"ISO 98765{marker} follows ISO 23456. Lag{marker} window is open."
    source = _source(text)
    config = CandidateConfig(gazetteer={"lag window": "concept"})
    assert [
        row.label for row in collect_candidates(source, config, apparatus_claims(source)).candidates
    ] == ["ISO 23456"]
    doc = source.docs[0]
    tainted = _source(text, tainted=True)
    assert not collect_candidates(tainted, config, apparatus_claims(tainted)).candidates
    # Whitespace between blocks must not turn the two blocks into one proposed label.
    split = text.index("window")
    fragments = (
        replace(doc.fragments[0], char_end=split - 1),
        replace(
            doc.fragments[0],
            page=PageLocator(kind="page", page=1, block_id="p0001-b0001"),
            char_start=split,
        ),
    )
    fragmented = replace(source, docs=(replace(doc, fragments=fragments),))
    assert [
        row.label
        for row in collect_candidates(fragmented, config, apparatus_claims(fragmented)).candidates
    ] == ["ISO 23456"]


def test_reference_normalization_preserves_exact_source_label() -> None:
    source = _source("The Cafe\u0301   Lattice sits beside Cafeteria Lattice.")
    config = CandidateConfig(gazetteer={"caf\u00e9 lattice": "concept"})
    found = collect_candidates(source, config, apparatus_claims(source)).candidates
    assert [row.label for row in found] == ["Cafe\u0301   Lattice"]


def test_inverted_index_names_are_excluded_with_their_claims() -> None:
    source = _source(
        "Orbits, frozen, 1\n"
        "van Vennick, Mira T., 1. See also Orbits, frozen\n"
        "O'Keel, A. N., see Orbits, frozen\n"
        "Cold sensors, 2",
        "index",
    )
    accepted = assemble_ontology(source, apparatus_claims(source))
    assert {item.key for item in accepted.concepts} == {"cold sensors", "orbits, frozen"}
    assert all(not item.aliases for item in accepted.concepts)
    candidates = collect_candidates(source, CandidateConfig(), apparatus_claims(source)).candidates
    assert {item.label for item in candidates} == {"Cold sensors", "Orbits, frozen"}
