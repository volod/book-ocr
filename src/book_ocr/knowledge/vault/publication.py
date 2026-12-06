"""Build the accepted ontology and term review together for one vault."""

from pathlib import Path

from book_ocr.contracts.graph import EntityNode
from book_ocr.contracts.ontology import BookOntology
from book_ocr.contracts.term_candidates import BookTermCandidates
from book_ocr.knowledge.apparatus.read import apparatus_claims
from book_ocr.knowledge.candidates.build import CANDIDATES_RELATIVE, term_candidates_json
from book_ocr.knowledge.candidates.config import load_candidate_config
from book_ocr.knowledge.candidates.extract import collect_candidates
from book_ocr.knowledge.graph.native import term_graph
from book_ocr.knowledge.graph.skos import skos_turtle
from book_ocr.knowledge.graph.terms import entity_nodes
from book_ocr.knowledge.ontology.build import (
    ONTOLOGY_DIRNAME,
    ONTOLOGY_FILENAME,
    ontology_from_source,
    ontology_json,
)
from book_ocr.knowledge.ontology.source import book_source
from book_ocr.knowledge.taxonomy.build import MAPPINGS_RELATIVE, alignment_for_vault, taxonomy_json
from book_ocr.knowledge.vault.metadata import TURTLE_PATH, OntologyProfile, concept_paths
from book_ocr.knowledge.vault.notes import (
    CANDIDATES_NOTE,
    CONCEPTS_HUB,
    PROPOSALS_NOTE,
    add_mapping_notes,
    ontology_notes,
)
from book_ocr.knowledge.vault.profiles import apply_profile
from book_ocr.knowledge.vault.taxonomy import VaultTaxonomy
from book_ocr.recovery.publication.citations.grammar import ReferenceGrammar
from book_ocr.recovery.publication.vault.types import BookLoad, RenderContext

RECORDS_NOTE = f"{ONTOLOGY_DIRNAME}/Ontology_records.md"
_TOC = "00_Table_of_Contents.md"


def vault_ontology(
    run_dir: Path,
    loaded: BookLoad,
    section_cap: int,
    ctx: RenderContext,
    grammar: ReferenceGrammar,
    candidate_config: Path | None,
    profile: OntologyProfile | None,
) -> tuple[dict[str, bytes], dict[str, str]]:
    config = load_candidate_config(candidate_config)
    source = book_source(loaded, section_cap, ctx.book, grammar)
    claims = apparatus_claims(source)
    record = ontology_from_source(source, claims)
    candidates = collect_candidates(source, config, claims)
    assets = {
        f"{ONTOLOGY_DIRNAME}/{ONTOLOGY_FILENAME}": ontology_json(record).encode("utf-8"),
        CANDIDATES_RELATIVE: term_candidates_json(candidates).encode("ascii"),
    }
    notes = ontology_notes(record, ctx.book, ctx.content_href, candidates, ctx.labels, source.pages)
    alignment = alignment_for_vault(run_dir, source, record, candidates)
    if alignment is not None:
        assets[MAPPINGS_RELATIVE] = taxonomy_json(alignment).encode("ascii")
        add_mapping_notes(notes, record.concepts, alignment, MAPPINGS_RELATIVE, ctx.labels)
    if profile is not None:
        entities: list[EntityNode] = []
        if profile == OntologyProfile.OPEN_ONTOLOGIES:
            graph = term_graph(source, record, candidates, alignment)
            assets[TURTLE_PATH] = skos_turtle(graph).encode("ascii")
            entities = [node for node in graph.nodes if isinstance(node, EntityNode)]
        elif profile == OntologyProfile.ONTOMARK:
            entities = list(entity_nodes(source, candidates))
        taxonomy = VaultTaxonomy(alignment, concept_paths(record.concepts))
        assets.update(apply_profile(profile, notes, record, taxonomy, ctx.book, entities))
    if notes:
        notes[RECORDS_NOTE] = _records_note(record, candidates, sorted(assets), set(notes))
    return assets, notes


def _records_note(
    record: BookOntology, candidates: BookTermCandidates, files: list[str], notes: set[str]
) -> str:
    """A note beside the ontology records: Obsidian lists notes only, so the folder looks empty."""
    held = {
        f"{ONTOLOGY_DIRNAME}/{ONTOLOGY_FILENAME}": (
            f"{len(record.concepts)} concepts, {len(record.relationships)} relationships, "
            f"{len(record.proposals)} proposals in review"
        ),
        CANDIDATES_RELATIVE: f"{len(candidates.candidates)} term candidates",
    }
    rows = [
        f"| `{name}` | {held.get(name, 'export record')} |"
        for name in files
        if name.startswith(f"{ONTOLOGY_DIRNAME}/")
    ]
    readable = [
        f"- [{title}](../{path})"
        for title, path in (
            ("Concepts", CONCEPTS_HUB),
            ("Proposals in review", PROPOSALS_NOTE),
            ("Term candidates", CANDIDATES_NOTE),
        )
        if path in notes
    ]
    intro = [
        "The machine-readable ontology of this book, for import into a knowledge base.",
        "Obsidian lists only notes, so these files do not appear in its file explorer.",
        "Read them as notes here:",
    ]
    head = [f"[Contents](../{_TOC})", "", "# Ontology records", ""]
    table = ["| File | Holds |", "| --- | --- |", *rows]
    return "\n".join([*head, *intro, "", *readable, "", *table, ""])
