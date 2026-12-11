"""Write a scanned book's ledger as a corpus ``ingest-corpus`` already reads.

One content file becomes one document. The document id follows the text, so a
second projection of the same ledger writes the same bytes. A changed text is
a new document whose ``revision_of`` names the previous file.
"""

import logging
from dataclasses import dataclass
from pathlib import Path
from typing import cast

from book_ocr.contracts.projection import REDISTRIBUTION_CLASSES, RedistributionClass
from book_ocr.recovery.document.flow.types import FlowRules
from book_ocr.recovery.pipeline.source import refuse_source_overlap
from book_ocr.recovery.publication.citations.catalog import build_catalog
from book_ocr.recovery.publication.citations.grammar import ReferenceGrammar, load_grammar
from book_ocr.recovery.publication.projection.front import with_front_matter
from book_ocr.recovery.publication.projection.identity import (
    document_id,
    load_priors,
    logical_key,
    part_indexes,
    redeclared,
    revision_of,
    text_sha256,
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
    write_scan_condition,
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

_LOG = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class ProjectionResult:
    """What one projection wrote."""

    out_dir: Path
    documents: tuple[str, ...]
    revisions: int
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
) -> ProjectionResult:
    """Project ``run_dir`` into ``out_dir``. ``licence`` has no default."""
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
    catalog = build_catalog(files, loaded.structure, grammar)
    prepared = identified(documents)
    technical = technical_identities(blocks, loaded.structure)
    sidecars = reference_sidecars(prepared, loaded.structure, catalog, grammar, technical)
    spoken = _language(language, [item.recovered for item in documents])
    priors = load_priors(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    # Before the documents: a consumer that finds a document finds the scan's condition too.
    condition = scan_condition(loaded, chosen)
    write_scan_condition(out_dir, condition)
    written: list[str] = []
    revisions = 0
    source = Path(loaded.config.source.original_path).name
    digest = loaded.config.source.sha256
    identity = _identity_fields(loaded)
    for (item, doc_id), sidecar in zip(prepared, sidecars, strict=True):
        content_sha = text_sha256(item.text)
        link = revision_of(priors, item.key, content_sha)
        if link and all(prior.doc_id != doc_id for prior in priors):
            revisions += 1
        write_document(
            out_dir,
            item,
            doc_id=doc_id,
            revision=link,
            licence=chosen,
            language=spoken,
            source=source,
            digest=digest,
            run_id=loaded.config.run_id,
            captured=loaded.config.created_at,
            references=sidecar,
            identity=identity,
        )
        written.append(doc_id)
    earlier = [doc for doc in redeclared(priors, digest, chosen) if doc not in written]
    for doc_id in earlier:
        redeclare_licence(out_dir, doc_id, chosen)
    if earlier:
        _LOG.info("[book-ocr] project %s earlier revision(s) now %s", len(earlier), chosen)
    _LOG.info(
        "[book-ocr] project %s document(s), %s revision(s) -> %s",
        len(written),
        revisions,
        out_dir,
    )
    return ProjectionResult(out_dir, tuple(written), revisions, loaded_citation(loaded))


def require_licence(licence: str | None) -> RedistributionClass:
    """The operator-declared class. Missing and unknown values refuse."""
    allowed = ", ".join(REDISTRIBUTION_CLASSES)
    if licence is None or not licence.strip():
        raise ValueError(f"redistribution class is required; pass --licence ({allowed})")
    chosen = licence.strip()
    if chosen not in REDISTRIBUTION_CLASSES:
        raise ValueError(f"unknown redistribution class {chosen!r}; choose one of {allowed}")
    return cast(RedistributionClass, chosen)


def identified(documents: list[ProjectedDocument]) -> list[tuple[ProjectedDocument, str]]:
    """Each document with the corpus id its text gives it."""
    return [(item, document_id(item.key, text_sha256(item.text))) for item in documents]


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
    digest = loaded.config.source.sha256
    citation = loaded_citation(loaded)
    projected: list[ProjectedDocument] = []
    for file, part, named in zip(files, indexes, note_parts(files), strict=True):
        rendered = render_content(file, ctx)
        if rendered is None:
            continue
        key = logical_key(digest, file.node.node_id, part)
        name, start = "", 0
        if citation:
            name = note_name(file, loaded.structure, citation, named)
            rendered, start = with_front_matter(rendered, name)
        projected.append(
            ProjectedDocument(
                key, rendered.text, rendered.pages, file.stem, file.node.node_id, start, name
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
