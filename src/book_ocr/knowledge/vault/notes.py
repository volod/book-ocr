"""The Obsidian view of the ontology: a concepts hub, one note per concept, and the proposals.

Concept notes sit in ``concepts/`` and link every assertion to the vault anchor of its evidence,
so a reader opens the passage the concept came from. An index locator links the page the index
cites, in the vault and in the PDF ([locators](locators.py)). Proposals sit in ``review/ontology/``.
The view adds notes and never changes a content note. It writes no definition of its own: a
definition is the printed text, and a concept the glossary does not define has none.
"""

import json
import re

from book_ocr.contracts.markers import MARKER
from book_ocr.contracts.ontology import BookOntology, Concept, EvidenceSpan, Relationship
from book_ocr.contracts.taxonomy import BookTaxonomyMappings
from book_ocr.contracts.term_candidates import BookTermCandidates
from book_ocr.knowledge.ontology.source import PageMap
from book_ocr.knowledge.vault.locators import PageHref, locator_place
from book_ocr.recovery.document.structure.folios.page_labels import PageLabels
from book_ocr.recovery.publication.vault.names import ascii_slug

CONCEPTS_DIRNAME = "concepts"
CONCEPTS_HUB = "04_Concepts.md"
PROPOSALS_NOTE = "review/ontology/proposals.md"
CANDIDATES_NOTE = "review/ontology/term-candidates.md"
_TOC = "00_Table_of_Contents.md"
# Outgoing and incoming wording of each relationship kind on a concept note.
_WORDS: dict[str, tuple[str, str]] = {
    "broader": ("Broader", "Narrower"),
    "part-of": ("Part of", "Has part"),
    "related": ("Related", "Related"),
    "index-subentry": ("Index heading", "Index sub-entry"),
}


def ontology_notes(
    record: BookOntology,
    book: str,
    page_href: PageHref,
    candidates: BookTermCandidates,
    labels: PageLabels,
    pages: PageMap,
) -> dict[str, str]:
    """Relative path to Markdown. Empty when the book prints no concept and no proposal."""
    if not record.concepts and not record.proposals and not candidates.candidates:
        return {}
    names = note_names(record.concepts)
    notes = {CONCEPTS_HUB: _hub(record, names, candidates)}
    by_id = {concept.concept_id: concept for concept in record.concepts}
    for concept in record.concepts:
        path = f"{CONCEPTS_DIRNAME}/{names[concept.concept_id]}.md"
        notes[path] = _concept(
            concept, record.relationships, by_id, names, book, (page_href, pages), labels
        )
    if record.proposals:
        notes[PROPOSALS_NOTE] = _proposals(record, names, labels)
    if candidates.candidates:
        notes[CANDIDATES_NOTE] = _candidates(candidates, labels)
    return notes


def add_mapping_notes(
    notes: dict[str, str],
    concepts: list[Concept],
    record: BookTaxonomyMappings,
    path: str,
    labels: PageLabels,
) -> None:
    """Add reviewed reference mappings to concept notes and link the full alignment."""
    names = note_names(concepts)
    schemes = {scheme.scheme_id: scheme for scheme in record.schemes}
    rows: dict[str, list[str]] = {}
    for mapping in record.mappings:
        if mapping.state != "accepted":
            continue
        scheme = schemes[mapping.scheme_id]
        citation = _evidence(mapping.evidence, labels)
        label = note_text(mapping.reference_label)
        publication = note_text(f"{scheme.publisher}, {scheme.edition}, {scheme.verification}")
        line = f"- {mapping.kind} {label} ({publication}) -- {citation}"
        rows.setdefault(mapping.concept_id, []).append(
            line.encode("ascii", errors="xmlcharrefreplace").decode("ascii")
        )
    for concept_id, lines in rows.items():
        note = f"{CONCEPTS_DIRNAME}/{names[concept_id]}.md"
        notes[note] += "\n## Reference taxonomy mappings\n\n" + "\n".join(lines) + "\n"
    if CONCEPTS_HUB in notes:
        notes[CONCEPTS_HUB] += f"\n[Reference taxonomy mappings]({path})\n"


def note_names(concepts: list[Concept]) -> dict[str, str]:
    """Concept id to note name: the label's ASCII slug, the sense, then a counter."""
    names: dict[str, str] = {}
    used: set[str] = set()
    for concept in concepts:
        base = ascii_slug(concept.label) or "concept"
        if concept.sense is not None:
            base = f"{base}-{concept.sense}"
        name, suffix = base, 2
        while name in used:
            name, suffix = f"{base}-{suffix}", suffix + 1
        used.add(name)
        names[concept.concept_id] = name
    return names


def display(concept: Concept) -> str:
    return concept.label if concept.sense is None else f"{concept.label} ({concept.sense})"


def _hub(record: BookOntology, names: dict[str, str], candidates: BookTermCandidates) -> str:
    rows = [f"[Contents]({_TOC})", "", "# Concepts", ""]
    if record.proposals:
        rows += [f"[Proposals in review]({PROPOSALS_NOTE}): {len(record.proposals)}", ""]
    if candidates.candidates:
        rows += [f"[Term candidates]({CANDIDATES_NOTE}): {len(candidates.candidates)}", ""]
    ordered = sorted(record.concepts, key=lambda item: (display(item).casefold(), item.key))
    rows += [
        f"- [{note_text(display(item))}]({CONCEPTS_DIRNAME}/{names[item.concept_id]}.md)"
        for item in ordered
    ] or ["None."]
    return "\n".join(rows) + "\n"


def _concept(
    concept: Concept,
    relationships: list[Relationship],
    by_id: dict[str, Concept],
    names: dict[str, str],
    book: str,
    pages: tuple[PageHref, PageMap],
    labels: PageLabels,
) -> str:
    page_href, page_map = pages
    rows = [
        *_front(concept, book),
        "",
        f"[Contents](../{_TOC}) | [Concepts](../{CONCEPTS_HUB})",
        "",
        f"# {note_text(display(concept))}",
        "",
    ]
    if concept.definition is not None:
        rows += [
            "## Definition",
            "",
            _quote(concept.definition),
            "",
            *_links(concept.evidence, "definition", labels),
            "",
        ]
    if concept.aliases:
        rows += ["## Aliases", ""]
        rows += [
            f"- {note_text(alias.label)} -- {_evidence(alias.evidence, labels)}"
            for alias in concept.aliases
        ]
        rows.append("")
    related = _relations(concept, relationships, by_id, names, labels)
    if related:
        rows += ["## Relationships", "", *related, ""]
    if concept.locators:
        rows += ["## Index", ""]
        for locator in concept.locators:
            where = locator_place(locator, page_map, labels, page_href, "../")
            label = ", ".join(
                note_text(part) for part in (locator.heading, locator.subentry) if part
            )
            evidence = _evidence([locator.evidence], labels)
            rows.append(f"- {label}: index cites p. {locator.printed}, {where} -- {evidence}")
        rows.append("")
    rows += ["## Evidence", "", *_links(concept.evidence, None, labels)]
    return "\n".join(rows) + "\n"


def _front(concept: Concept, book: str) -> list[str]:
    aliases = [alias.label for alias in concept.aliases]
    return [
        "---",
        "bocr_kind: concept",
        f"bocr_concept_id: {json.dumps(concept.concept_id)}",
        f"book: {json.dumps(book)}",
        f"aliases: {json.dumps(aliases, ensure_ascii=False)}",
        "---",
    ]


def _relations(
    concept: Concept,
    relationships: list[Relationship],
    by_id: dict[str, Concept],
    names: dict[str, str],
    labels: PageLabels,
) -> list[str]:
    rows: list[str] = []
    for relation in relationships:
        if concept.concept_id not in (relation.subject, relation.object):
            continue
        outgoing = relation.subject == concept.concept_id
        other = by_id[relation.object if outgoing else relation.subject]
        word = _WORDS[relation.kind][0 if outgoing else 1]
        link = f"[{note_text(display(other))}]({names[other.concept_id]}.md)"
        rows.append(
            f"- {word}: {link} ({relation.basis}) -- {_evidence(relation.evidence, labels)}"
        )
    return rows


def _links(evidence: list[EvidenceSpan], role: str | None, labels: PageLabels) -> list[str]:
    rows: list[str] = []
    for item in evidence:
        if role is not None and item.role != role:
            continue
        line = f"- {item.role}: {_evidence([item], labels)}"
        if line not in rows:
            rows.append(line)
    return rows


def _evidence(evidence: list[EvidenceSpan], labels: PageLabels, up: str = "../") -> str:
    """Links to each evidence anchor, from a note ``up`` below the vault root."""
    links: list[str] = []
    for item in evidence:
        link = f"[{labels.page(item.pdf_page)}]({up}{item.vault_file}#^{item.vault_anchor})"
        if link not in links:
            links.append(link)
    return ", ".join(links)


def _proposals(record: BookOntology, names: dict[str, str], labels: PageLabels) -> str:
    by_id = {concept.concept_id: concept for concept in record.concepts}
    up = "../" * PROPOSALS_NOTE.count("/")
    rows = [
        f"[Contents]({up}{_TOC}) | [Concepts]({up}{CONCEPTS_HUB})",
        "",
        "# Ontology proposals",
        "",
    ]
    for proposal in record.proposals:
        rows.append(f"- {proposal.kind}, {proposal.reason}: {note_text(_shown(proposal.label))}")
        if proposal.relation:
            rows.append(
                f"  - {proposal.relation}: {note_text(_shown(proposal.subject_label))} -> "
                f"{note_text(_shown(proposal.object_label))}"
            )
        elif proposal.object_label:
            rows.append(f"  - names: {note_text(_shown(proposal.object_label))}")
        if proposal.candidates:
            links = ", ".join(
                f"[{note_text(display(by_id[cid]))}]({up}{CONCEPTS_DIRNAME}/{names[cid]}.md)"
                for cid in proposal.candidates
            )
            rows.append(f"  - candidates: {links}")
        rows.append(f"  - evidence: {_evidence(proposal.evidence, labels, up)}")
    return "\n".join(rows) + "\n"


def _shown(text: str) -> str:
    """Printed text with each machine token shown as a plain flag; the passage keeps the marker."""
    return MARKER.sub("[unresolved]", text)


def _candidates(record: BookTermCandidates, labels: PageLabels) -> str:
    up = "../" * CANDIDATES_NOTE.count("/")
    rows = [f"[Contents]({up}{_TOC}) | [Concepts]({up}{CONCEPTS_HUB})", "", "# Term candidates"]
    current = ""
    for candidate in record.candidates:
        if candidate.term_type != current:
            current = candidate.term_type
            rows.extend(("", f"## {current.title()}", ""))
        label = (
            note_text(candidate.label).encode("ascii", errors="xmlcharrefreplace").decode("ascii")
        )
        rows.append(
            f"- {label} ({candidate.evidence.method}) {_evidence([candidate.evidence], labels, up)}"
        )
        if candidate.support:
            rows.append(f"  - Printed context {_evidence(candidate.support, labels, up)}")
    return "\n".join(rows) + "\n"


def _quote(text: str) -> str:
    return f"> {note_text(text)}"


def note_text(text: str) -> str:
    """Printed words on one line, escaped so Obsidian reads no link, tag, or anchor in them."""
    return re.sub(r"([\[\]#^|*_`<>])", r"\\\1", " ".join(text.split()))
