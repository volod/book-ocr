"""Build the accepted ontology and term review together for one vault."""

from pathlib import Path

from book_ocr.contracts.graph import EntityNode
from book_ocr.ontology.apparatus import apparatus_claims
from book_ocr.ontology.build import (
    ONTOLOGY_DIRNAME,
    ONTOLOGY_FILENAME,
    ontology_from_source,
    ontology_json,
)
from book_ocr.ontology.candidate_build import CANDIDATES_RELATIVE, term_candidates_json
from book_ocr.ontology.candidate_config import load_candidate_config
from book_ocr.ontology.candidates import collect_candidates
from book_ocr.ontology.graph_terms import entity_nodes
from book_ocr.ontology.native_graph import term_graph
from book_ocr.ontology.skos import skos_turtle
from book_ocr.ontology.source import book_source
from book_ocr.ontology.taxonomy_build import MAPPINGS_RELATIVE, alignment_for_vault, taxonomy_json
from book_ocr.ontology.vault import add_mapping_notes, ontology_notes
from book_ocr.render.grammar import ReferenceGrammar
from book_ocr.render.ontology_metadata import TURTLE_PATH, OntologyProfile, concept_paths
from book_ocr.render.ontology_profiles import apply_profile
from book_ocr.render.ontology_taxonomy import VaultTaxonomy
from book_ocr.render.types import BookLoad, RenderContext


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
    notes = ontology_notes(record, ctx.book, ctx.content_href, candidates)
    alignment = alignment_for_vault(run_dir, source, record, candidates)
    if alignment is not None:
        assets[MAPPINGS_RELATIVE] = taxonomy_json(alignment).encode("ascii")
        add_mapping_notes(notes, record.concepts, alignment, MAPPINGS_RELATIVE)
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
    return assets, notes
