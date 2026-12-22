"""Write a scanned book's ledger as a corpus ``ingest-corpus`` already reads.

One content file becomes one document. The document key follows the segmentation and the text, so
a second projection of the same ledger writes the same bytes. A changed text is a new document
and one new publication, chained to the previous one in the history the caller names.
"""

import logging
from dataclasses import dataclass
from pathlib import Path
from typing import cast

from book_ocr.contracts.projection import REDISTRIBUTION_CLASSES, RedistributionClass
from book_ocr.contracts.publication import PublicationHistory
from book_ocr.contracts.segmentation import part_indexes
from book_ocr.recovery.document.flow.types import FlowRules
from book_ocr.recovery.pipeline.source import refuse_source_overlap
from book_ocr.recovery.publication.citations.catalog import build_catalog
from book_ocr.recovery.publication.citations.grammar import ReferenceGrammar, load_grammar
from book_ocr.recovery.publication.projection.front import with_front_matter
from book_ocr.recovery.publication.projection.history import (
    HistoryState,
    advance,
    published_history,
    require_extension,
)
from book_ocr.recovery.publication.projection.identity import (
    IdentifiedDocument,
    identified,
    segmentation_of,
)
from book_ocr.recovery.publication.projection.language import detect_language
from book_ocr.recovery.publication.projection.references import reference_sidecars
from book_ocr.recovery.publication.projection.technical import technical_identities
from book_ocr.recovery.publication.projection.text import render_content
from book_ocr.recovery.publication.projection.write import (
    DocumentIdentityFields,
    ProjectedDocument,
    redeclare_licence,
    write_document,
    write_history,
    write_scan_condition,
    write_segmentation,
)
from book_ocr.recovery.publication.published import published_book
from book_ocr.recovery.publication.vault.constants import SECTION_CAP_FLOOR, SECTION_CHAR_CAP
from book_ocr.recovery.publication.vault.defects.scan_defects import scan_condition
from book_ocr.recovery.publication.vault.file_names import vault_names
from book_ocr.recovery.publication.vault.names import (
    anchor_map,
    book_slug,
    equation_numbers,
    heading_levels,
)
from book_ocr.recovery.publication.vault.notes.citation import (
    default_slug,
    loaded_citation,
    note_name,
    note_parts,
)
from book_ocr.recovery.publication.vault.notes.documents import layout_files
from book_ocr.recovery.publication.vault.notes.segment import prepare, section_spans
from book_ocr.recovery.publication.vault.text.flow_units import citation_reader, flow_numbers
from book_ocr.recovery.publication.vault.types import (
    BookLoad,
    RenderBlock,
    RenderContext,
    VaultFile,
)
from book_ocr.support.fsutil import directory_lock

_LOG = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class ProjectionResult:
    """What one projection wrote: its document keys, new publications of parts that had one, and
    the history a later projection or package names as its previous one."""

    out_dir: Path
    documents: tuple[str, ...]
    revisions: int
    history: HistoryState
    citation: str = ""


def project_corpus(
    run_dir: Path,
    out_dir: Path,
    licence: str,
    *,
    language: str | None = None,
    section_cap: int = SECTION_CHAR_CAP,
    slug: str | None = None,
    reference_grammar: Path | None = None,
    history: HistoryState | None = None,
    history_id: str | None = None,
) -> ProjectionResult:
    """Project ``run_dir`` into ``out_dir``. ``licence`` has no default.

    ``history`` is the publication history this projection continues, or none for a first
    publication; ``history_id`` names a new independent history. A directory that already holds a
    history of this source is only extended, never reset.
    """
    chosen = require_licence(licence)
    if section_cap < SECTION_CAP_FLOOR:
        raise ValueError(f"section cap must be at least {SECTION_CAP_FLOOR}")
    loaded = published_book(run_dir)
    _refuse(out_dir, run_dir, loaded.pdf)
    name = _slug(slug, loaded)
    blocks = prepare(loaded.blocks, loaded.structure)
    grammar = load_grammar(reference_grammar)
    documents, files = project_documents(loaded, blocks, section_cap, name, grammar)
    if not documents:
        raise ValueError(f"{run_dir} has no content to project")
    digest = loaded.config.source.sha256
    segmentation = segmentation_of(digest, files)
    prepared = identified(documents, segmentation)
    state = advance(history, segmentation, prepared, history_id)
    catalog = build_catalog(files, loaded.structure, grammar)
    technical = technical_identities(blocks, loaded.structure)
    sidecars = reference_sidecars(prepared, loaded.structure, catalog, grammar, technical)
    spoken = _language(language, [item.recovered for item in documents])
    out_dir.mkdir(parents=True, exist_ok=True)
    with directory_lock(out_dir):
        require_extension(published_history(out_dir, digest), state, out_dir)
        # Before the documents: a consumer that finds a document finds the scan's condition too.
        write_scan_condition(out_dir, scan_condition(loaded, chosen))
        _write_documents(out_dir, loaded, prepared, sidecars, state.record, chosen, spoken)
        for descriptor in state.segmentations.values():
            write_segmentation(out_dir, descriptor)
        # Last: an interrupted projection leaves the head it started from.
        write_history(out_dir, state.record)
        earlier = redeclare_licence(out_dir, digest, chosen)
    if earlier:
        _LOG.info("[book-ocr] project %s earlier revision(s) now %s", earlier, chosen)
    revisions = _revisions(history, state.record)
    _LOG.info(
        "[book-ocr] project %s document(s), %s revision(s) -> %s",
        len(prepared),
        revisions,
        out_dir,
    )
    return ProjectionResult(
        out_dir,
        tuple(item.doc_id for item in prepared),
        revisions,
        state,
        loaded_citation(loaded),
    )


def _write_documents(
    out_dir: Path,
    loaded: BookLoad,
    prepared: list[IdentifiedDocument],
    sidecars: list[str],
    record: PublicationHistory,
    licence: RedistributionClass,
    language: str,
) -> None:
    config = loaded.config
    identity = _identity_fields(loaded)
    for document, publication, sidecar in zip(
        prepared, record.current_publications(), sidecars, strict=True
    ):
        write_document(
            out_dir,
            document.item,
            publication=publication,
            licence=licence,
            language=language,
            source=Path(config.source.original_path).name,
            digest=config.source.sha256,
            run_id=config.run_id,
            captured=config.created_at,
            references=sidecar,
            identity=identity,
        )


def _revisions(previous: HistoryState | None, record: PublicationHistory) -> int:
    """Publications this projection added to parts that already had one."""
    known = {row.publication for row in previous.record.publications} if previous else set()
    return sum(
        row.previous is not None and row.publication not in known for row in record.publications
    )


def require_licence(licence: str | None) -> RedistributionClass:
    """The operator-declared class. Missing and unknown values refuse."""
    allowed = ", ".join(REDISTRIBUTION_CLASSES)
    if licence is None or not licence.strip():
        raise ValueError(f"redistribution class is required; pass --licence ({allowed})")
    chosen = licence.strip()
    if chosen not in REDISTRIBUTION_CLASSES:
        raise ValueError(f"unknown redistribution class {chosen!r}; choose one of {allowed}")
    return cast(RedistributionClass, chosen)


def project_documents(
    loaded: BookLoad,
    blocks: list[RenderBlock],
    section_cap: int,
    slug: str,
    grammar: ReferenceGrammar,
) -> tuple[list[ProjectedDocument], list[VaultFile]]:
    """The corpus documents and the vault files they render from, before anything is written."""
    ctx = _context(loaded, slug, grammar)
    files = layout_files(section_spans(blocks, loaded.structure), section_cap, slug, ctx)
    indexes = part_indexes([file.node.node_id for file in files])
    citation = loaded_citation(loaded)
    projected: list[ProjectedDocument] = []
    for file, part, named in zip(files, indexes, note_parts(files), strict=True):
        rendered = render_content(file, ctx)
        if rendered is None:
            continue
        name, start = "", 0
        if citation:
            name = note_name(file, loaded.structure, citation, named)
            rendered, start = with_front_matter(rendered, name)
        projected.append(
            ProjectedDocument(
                rendered.text, rendered.pages, file.stem, file.node.node_id, part, start, name
            )
        )
    return projected, files


def _identity_fields(loaded: BookLoad) -> DocumentIdentityFields | None:
    identity = loaded.identity
    if identity is None:
        return None
    tokens = tuple(token.token for token in identity.text_key.tokens)
    return DocumentIdentityFields(identity.citation, identity.level, tokens)


def _context(loaded: BookLoad, slug: str, grammar: ReferenceGrammar) -> RenderContext:
    return RenderContext(
        book=slug,
        fallback=False,
        anchors=anchor_map(loaded.structure),
        equations=equation_numbers(loaded.structure),
        assets={},
        levels=heading_levels(loaded.structure),
        content_href=lambda page: f"#page={page}",
        toc_href=lambda page: f"#page={page}",
        flow_rules=FlowRules(citation_reader(grammar), turned=loaded.turned),
        flow_numbers=flow_numbers(loaded.structure),
        index_titles=grammar.index_titles,
        names=vault_names(loaded.structure),
    )


def _slug(requested: str | None, loaded: BookLoad) -> str:
    slug = requested or default_slug(loaded)
    if slug != book_slug(slug):
        raise ValueError("slug must be lowercase ASCII words and hyphens")
    return slug


def _language(requested: str | None, texts: list[str]) -> str:
    if requested is not None and requested.strip():
        return requested.strip()
    return detect_language("\n".join(texts))


def _refuse(dest: Path, run_dir: Path, pdf: Path) -> None:
    dest_real = dest.resolve()
    run_real = run_dir.resolve()
    if dest_real == run_real or dest_real in run_real.parents:
        raise ValueError(f"refusing to replace the run directory {run_dir}")
    refuse_source_overlap(pdf, dest)
