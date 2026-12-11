"""Render one book-ocr run as an Obsidian vault.

The ledger stays the source. This writes the notes, the figure crops, and the
source PDF under the policy the operator chose, then swaps that tree into
place.
"""

import json
import logging
import os
from collections.abc import Callable
from dataclasses import dataclass, replace
from pathlib import Path

from book_ocr.contracts.blocks import Region
from book_ocr.knowledge import OntologyProfile
from book_ocr.recovery.document.assets.constants import FIGURE_RECORD_FILENAME
from book_ocr.recovery.document.flow.types import FlowRules
from book_ocr.recovery.document.structure.io import structure_path
from book_ocr.recovery.pipeline.constants import (
    SOURCE_POLICIES,
    SOURCE_POLICY_REFERENCE,
    SOURCE_POLICY_SYMLINK,
)
from book_ocr.recovery.pipeline.ranges import page_id
from book_ocr.recovery.pipeline.source import refuse_source_overlap
from book_ocr.recovery.publication.citations.grammar import ReferenceGrammar, load_grammar
from book_ocr.recovery.publication.published import published_book
from book_ocr.recovery.publication.vault.constants import (
    FLOW_RECORD_FILENAME,
    OBSIDIAN_VERSION,
    PDF_PAGE_FRAGMENT,
    REFERENCE_FILENAME,
    REFERENCE_REPORT_FILENAME,
    RENDER_MANIFEST_FILENAME,
    SECTION_CAP_FLOOR,
    SECTION_CHAR_CAP,
    SOURCE_DIRNAME,
    SOURCE_PAGES_DIRNAME,
    VAULT_DIRNAME,
)
from book_ocr.recovery.publication.vault.defects.scan_defects import scan_defects
from book_ocr.recovery.publication.vault.file_names import vault_names
from book_ocr.recovery.publication.vault.names import (
    anchor_map,
    book_slug,
    equation_numbers,
    heading_levels,
    source_filename,
)
from book_ocr.recovery.publication.vault.notes.citation import (
    cite_notes,
    default_slug,
    loaded_citation,
)
from book_ocr.recovery.publication.vault.notes.documents import layout_files, render_markdown
from book_ocr.recovery.publication.vault.notes.references import reference_json, reference_line
from book_ocr.recovery.publication.vault.notes.segment import Span, prepare, section_spans
from book_ocr.recovery.publication.vault.publish import Asset, Crop, publish
from book_ocr.recovery.publication.vault.text.flow_record import flow_line, flow_record, flow_totals
from book_ocr.recovery.publication.vault.text.flow_units import citation_reader, flow_numbers
from book_ocr.recovery.publication.vault.text.technical_assets import technical_assets
from book_ocr.recovery.publication.vault.types import (
    BookLoad,
    RenderBlock,
    RenderContext,
    VaultFile,
)
from book_ocr.recovery.recognition.engines.image import png_size
from book_ocr.recovery.review.constants import CROP_PADDING_PX
from book_ocr.recovery.review.crops import padded_box

_LOG = logging.getLogger(__name__)
Href = Callable[[int], str]


@dataclass(frozen=True, slots=True)
class RenderOptions:
    """What an operator can change without touching the book's structure."""

    output: Path | None = None
    source_policy: str = SOURCE_POLICY_SYMLINK
    page_fallback: bool = False
    section_cap: int = SECTION_CHAR_CAP
    slug: str | None = None
    reference_grammar: Path | None = None
    candidate_config: Path | None = None
    ontology_profile: OntologyProfile | None = None


def build_vault(run_dir: Path, options: RenderOptions | None = None) -> Path:
    """Write the vault and return its directory. A second call writes the same bytes."""
    opts = options or RenderOptions()
    _check(opts)
    loaded = published_book(run_dir)
    slug = opts.slug or default_slug(loaded)
    dest = opts.output if opts.output is not None else run_dir / VAULT_DIRNAME / slug
    _refuse(dest, run_dir, loaded.pdf)
    blocks = prepare(loaded.blocks, loaded.structure)
    spans = section_spans(blocks, loaded.structure)
    # Imported here so asset code can import the renderer without a cycle.
    from book_ocr.knowledge import CONCEPTS_HUB, vault_ontology
    from book_ocr.recovery.document.assets.extract import figure_assets

    planned = figure_assets(spans, loaded, slug, run_dir)
    _mark_ornaments(spans, planned.ornaments)
    formula_crops, table_images, table_evidence, technical = technical_assets(spans, loaded, slug)
    grammar = load_grammar(opts.reference_grammar)
    ctx = _context(
        loaded,
        dest,
        slug,
        opts,
        grammar,
        planned.paths,
        formula_crops,
        table_images,
        table_evidence,
        planned.captions,
        planned.suppressed,
    )
    files = layout_files(spans, opts.section_cap, slug, ctx)
    ontology, notes = vault_ontology(
        run_dir,
        loaded,
        opts.section_cap,
        ctx,
        grammar,
        opts.candidate_config,
        opts.ontology_profile,
    )
    hubs = (("Concepts", CONCEPTS_HUB),) if CONCEPTS_HUB in notes else ()
    docs, counts = render_markdown(files, loaded.structure, ctx, grammar, hubs)
    # The reading notes name the book; the knowledge notes keep their profiles' properties.
    docs = cite_notes(docs, loaded.structure, slug, ctx.citation)
    docs.update(notes)
    blobs: dict[str, Asset] = {rel: text.encode("utf-8") for rel, text in docs.items()}
    blobs.update(ontology)
    blobs[f"metadata/{RENDER_MANIFEST_FILENAME}"] = _manifest(loaded, slug, opts, files, run_dir)
    blobs[f"metadata/{REFERENCE_REPORT_FILENAME}"] = reference_json(counts)
    blobs[f"metadata/{FLOW_RECORD_FILENAME}"] = flow_record(files)
    blobs["metadata/document_structure.json"] = structure_path(run_dir).read_bytes()
    blobs[f"metadata/{FIGURE_RECORD_FILENAME}"] = planned.record
    blobs.update(planned.blobs)
    blobs.update(technical)
    blobs.update(_crops(blocks, loaded))
    blobs.update(_pages(loaded, opts))
    links = _source(loaded, dest, opts, blobs)
    publish(dest, blobs, links)
    failed = sum(1 for block in blocks if block.failed)
    _LOG.info(
        "[book-render] %s content files, %s failed pages, %s, %s -> %s",
        len(files),
        failed,
        reference_line(counts),
        flow_line(flow_totals(files)),
        dest,
    )
    return dest


def _check(opts: RenderOptions) -> None:
    if opts.ontology_profile is not None:
        OntologyProfile(opts.ontology_profile)
    if opts.source_policy not in SOURCE_POLICIES:
        raise ValueError(f"unknown source policy {opts.source_policy}")
    if opts.section_cap < SECTION_CAP_FLOOR:
        raise ValueError(f"section cap must be at least {SECTION_CAP_FLOOR}")
    if opts.slug is not None and opts.slug != book_slug(opts.slug):
        raise ValueError("slug must be lowercase ASCII words and hyphens")


def _refuse(dest: Path, run_dir: Path, pdf: Path) -> None:
    dest_real = dest.resolve()
    run_real = run_dir.resolve()
    if dest_real == run_real or dest_real in run_real.parents:
        raise ValueError(f"refusing to replace the run directory {run_dir}")
    refuse_source_overlap(pdf, dest)


def _context(
    loaded: BookLoad,
    dest: Path,
    slug: str,
    opts: RenderOptions,
    grammar: ReferenceGrammar,
    assets: dict[str, str],
    formula_crops: dict[str, str],
    table_images: dict[str, str],
    table_evidence: dict[str, str],
    figure_captions: dict[str, RenderBlock],
    suppressed: frozenset[str],
) -> RenderContext:
    pdf = _vault_pdf(dest, loaded.pdf, opts.source_policy)
    return RenderContext(
        book=slug,
        fallback=opts.page_fallback,
        anchors=anchor_map(loaded.structure),
        equations=equation_numbers(loaded.structure),
        assets=assets,
        levels=heading_levels(loaded.structure),
        content_href=_href(dest / "content", pdf),
        toc_href=_href(dest, pdf),
        pages_with_images=frozenset(loaded.images),
        formula_crops=formula_crops,
        table_images=table_images,
        table_evidence=table_evidence,
        figure_captions=figure_captions,
        suppressed=suppressed,
        flow_rules=FlowRules(citation_reader(grammar), turned=loaded.turned),
        flow_numbers=flow_numbers(loaded.structure),
        index_titles=grammar.index_titles,
        names=vault_names(loaded.structure),
        defects=tuple(scan_defects(loaded)),
        citation=loaded_citation(loaded),
    )


def _vault_pdf(dest: Path, pdf: Path, policy: str) -> Path:
    if policy == SOURCE_POLICY_REFERENCE:
        return pdf.resolve()
    return dest / SOURCE_DIRNAME / source_filename(pdf.name)


def _href(directory: Path, pdf: Path) -> Href:
    def href(page: int) -> str:
        rel = Path(os.path.relpath(pdf, directory)).as_posix()
        return f"{rel}#{PDF_PAGE_FRAGMENT}={page}"

    return href


def _mark_ornaments(spans: list[Span], ornaments: frozenset[str]) -> None:
    if not ornaments:
        return
    for span in spans:
        span.blocks = [
            replace(block, role="ornament") if block.block_id in ornaments else block
            for block in span.blocks
        ]


def _crops(blocks: list[RenderBlock], loaded: BookLoad) -> dict[str, Asset]:
    blobs: dict[str, Asset] = {}
    for block in blocks:
        image = loaded.images.get(block.pdf_page)
        if not block.crops or block.region is None or image is None:
            continue
        data = _crop_asset(image, block.region, CROP_PADDING_PX)
        if data is None:
            continue
        for _start, _end, rel in block.crops:
            blobs.setdefault(rel, data)
    return blobs


def _pages(loaded: BookLoad, opts: RenderOptions) -> dict[str, Asset]:
    if not opts.page_fallback:
        return {}
    blobs: dict[str, Asset] = {}
    width = loaded.config.source.page_count
    names = vault_names(loaded.structure)
    for pdf_page, image in sorted(loaded.images.items()):
        name = names.page_image(pdf_page, page_id(pdf_page, width))
        blobs[f"{SOURCE_DIRNAME}/{SOURCE_PAGES_DIRNAME}/{name}"] = image
    return blobs


def _source(
    loaded: BookLoad, dest: Path, opts: RenderOptions, blobs: dict[str, Asset]
) -> dict[str, Path]:
    name = source_filename(loaded.pdf.name)
    rel = f"{SOURCE_DIRNAME}/{name}"
    if opts.source_policy == "copy":
        blobs[rel] = loaded.pdf
        return {}
    if opts.source_policy == SOURCE_POLICY_SYMLINK:
        return {rel: loaded.pdf.resolve()}
    blobs[f"{SOURCE_DIRNAME}/{REFERENCE_FILENAME}"] = _reference(dest, loaded.pdf)
    return {}


def _reference(dest: Path, pdf: Path) -> bytes:
    rel = Path(os.path.relpath(pdf.resolve(), dest.resolve())).as_posix()
    return (rel + "\n").encode("ascii", "replace")


def _manifest(
    loaded: BookLoad, slug: str, opts: RenderOptions, files: list[VaultFile], run_dir: Path
) -> bytes:
    payload: dict[str, object] = {
        "book": slug,
        "content_files": [f"content/{file.stem}.md" for file in files],
        "obsidian_version": OBSIDIAN_VERSION,
        "page_fallback": opts.page_fallback,
        "pdf_page_fragment": PDF_PAGE_FRAGMENT,
        "run_dir": str(run_dir.resolve()),
        "section_char_cap": opts.section_cap,
        "source_policy": opts.source_policy,
        "source_sha256": loaded.config.source.sha256,
    }
    if opts.ontology_profile is not None:
        payload["ontology_profile"] = opts.ontology_profile
    text = json.dumps(payload, ensure_ascii=True, indent=2, sort_keys=True) + "\n"
    return text.encode("ascii")


def _crop_asset(image: Path, region: Region, padding: int) -> Crop | None:
    width, height = png_size(image)
    box = padded_box(region, (height, width), padding)
    return Crop(image, box) if box is not None else None
