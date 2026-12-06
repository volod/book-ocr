"""Check exact Unicode matching and the evidence behind a book acronym expansion."""

from pathlib import Path

from book_ocr.knowledge.apparatus.read import apparatus_claims
from book_ocr.knowledge.candidates.config import CandidateConfig
from book_ocr.knowledge.core.candidates.extract import collect_candidates
from book_ocr.knowledge.core.contracts.evidence import NoteLocator, PageLocator
from book_ocr.knowledge.core.contracts.taxonomy import TaxonomyMapping
from book_ocr.knowledge.core.ontology.assemble import assemble_ontology
from book_ocr.knowledge.core.ontology.documents import DocRole, Fragment, SourceDoc
from book_ocr.knowledge.core.taxonomy.input import load_scheme, read_scheme_input
from book_ocr.knowledge.core.taxonomy.match import propose_mappings
from book_ocr.knowledge.core.taxonomy.terms import BookTerms
from book_ocr.knowledge.ontology.source import BookSource
from book_ocr.testing.taxonomy_scheme import manifest


def _doc(text: str, role: DocRole, page: int) -> SourceDoc:
    block = Fragment(
        0,
        len(text),
        False,
        page=PageLocator(kind="page", page=page, block_id=f"p{page:04d}-b0000"),
        note=NoteLocator(kind="note", file="content/terms.md", anchor=f"p{page:04d}"),
    )
    return SourceDoc(f"doc-{page}", f"node-{page}", role, text, (block,), ())


def test_normalized_match_and_changed_printed_evidence(tmp_path: Path) -> None:
    path = tmp_path / "terms.csv"
    path.write_text(
        "id,pref_label,alt_labels,broader\ndpi,DPI,,\ncafe,Cafe\u0301,,\n", encoding="utf-8"
    )
    spec = read_scheme_input(manifest(path, "terms"))
    scheme = load_scheme(spec, tmp_path)

    def match(definition: str) -> dict[str, TaxonomyMapping]:
        glossary = _doc(
            f"Detector Pulse Integrator: {definition}\nCaf\u00e9: The operations room.",
            "glossary",
            1,
        )
        acronyms = _doc("DPI: Detector Pulse Integrator", "acronyms", 2)
        source = BookSource("a" * 64, (glossary, acronyms))
        terms = BookTerms(
            source, collect_candidates(source, CandidateConfig(), apparatus_claims(source))
        )
        return {
            row.reference_id: row
            for row in propose_mappings(
                assemble_ontology(source, apparatus_claims(source)), terms, scheme
            )
        }

    mappings = match("A counter that integrates pulses.")
    assert mappings["cafe"].kind == "exactMatch"
    row = mappings["dpi"]
    assert row.kind == "closeMatch" and row.method == "book-acronym"
    assert {span.page_number for span in row.evidence} == {1, 2}
    assert row.book_match == "Detector Pulse Integrator" and row.reference_match == "DPI"
    revised = match("A redundant counter that integrates pulses.")
    assert revised["dpi"].mapping_id != row.mapping_id
    assert revised["cafe"].mapping_id == mappings["cafe"].mapping_id
