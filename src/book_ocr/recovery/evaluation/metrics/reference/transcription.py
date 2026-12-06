"""The reference transcription a recovery score is computed against.

One directory, one JSON file per PDF page under ``pages/``. A page names its class, its printed
page number, and every block: kind, region, reading order, text, LaTeX for a formula, a cell tree
for a table, and a caption id for a figure. A version 2 page (``reference_flow``) holds the same
blocks as the fragments of ordered items, and loads as the version 1 page they read as, with its
items kept as flow spans. ``book-ocr score`` refuses a directory that breaks these rules before it
reports a number.
"""

import json
from pathlib import Path

from pydantic import Field, model_validator

from book_ocr.contracts.base import StrictRow
from book_ocr.contracts.blocks import BlockKind
from book_ocr.contracts.pilot_review import PilotReferenceAcceptance
from book_ocr.recovery.evaluation.metrics.constants import REFERENCE_PAGES_DIRNAME
from book_ocr.recovery.evaluation.metrics.reference.flow import RefFlowPage, is_flow_page
from book_ocr.recovery.evaluation.metrics.reference.parts import (
    RefCell,
    RefFlowSpan,
    RefRegion,
    RefTable,
)
from book_ocr.recovery.pipeline.cache import digest_json
from book_ocr.recovery.pipeline.source import sha256_file

__all__ = [
    "RefBlock",
    "RefCell",
    "RefFlowSpan",
    "RefPage",
    "RefRegion",
    "RefTable",
    "digest_pages",
    "load_reference",
    "parse_reference_page",
    "require_formulas",
    "verify_reference_digest",
]


class RefBlock(StrictRow):
    """One reference block. A figure points at the caption block that prints its caption."""

    block_id: str = Field(min_length=1)
    kind: BlockKind
    region: RefRegion
    reading_order: int = Field(ge=0)
    text: str = ""
    latex: str | None = None
    table: RefTable | None = None
    caption_id: str | None = None
    equation_number: str | None = None


class RefPage(StrictRow):
    """One PDF page of the reference transcription."""

    pdf_page: int = Field(ge=1)
    page_class: str = Field(min_length=1)
    printed_page: str | None = Field(min_length=1)
    width: int = Field(ge=1)
    height: int = Field(ge=1)
    blocks: list[RefBlock]
    # The items of a version 2 page, in reading order. None on a version 1 page.
    flow: list[RefFlowSpan] | None = None

    @model_validator(mode="after")
    def _page_is_consistent(self) -> "RefPage":
        errors = page_errors(self) + _flow_errors(self)
        if errors:
            raise ValueError("; ".join(errors))
        return self


def page_errors(page: RefPage) -> list[str]:
    """Structural problems on one page. Empty when the page can be scored."""
    errors: list[str] = []
    _reject_duplicates(errors, "block ids repeat", [block.block_id for block in page.blocks])
    _reject_duplicates(
        errors, "reading orders repeat", [block.reading_order for block in page.blocks]
    )
    captions = {block.block_id for block in page.blocks if block.kind == "caption"}
    for block in page.blocks:
        errors.extend(_block_errors(page, block, captions))
    return errors


def _flow_errors(page: RefPage) -> list[str]:
    if page.flow is None:
        return []
    joined = [block_id for span in page.flow for block_id in span.block_ids]
    ordered = [block.block_id for block in sorted(page.blocks, key=lambda b: b.reading_order)]
    return [] if joined == ordered else ["flow items do not hold the blocks in reading order"]


def parse_reference_page(data: object) -> RefPage:
    """Either reference version as the page the metrics read. Refuses a version 1 page with flow."""
    if is_flow_page(data):
        return RefPage.model_validate(RefFlowPage.model_validate(data).flattened())
    if isinstance(data, dict) and data.get("flow") is not None:
        raise ValueError("flow is read from items; write the page as reference_version 2")
    return RefPage.model_validate(data)


def _reject_duplicates(errors: list[str], message: str, values: list[object]) -> None:
    if len(values) != len(set(values)):
        errors.append(message)


def _block_errors(page: RefPage, block: RefBlock, captions: set[str]) -> list[str]:
    return _region_errors(page, block) + _kind_errors(block, captions)


def _region_errors(page: RefPage, block: RefBlock) -> list[str]:
    box = block.region
    errors: list[str] = []
    if box.x1 <= box.x0 or box.y1 <= box.y0:
        errors.append(f"{block.block_id} region has no area")
    if box.x1 > page.width or box.y1 > page.height:
        errors.append(f"{block.block_id} region extends outside the page")
    return errors


def _kind_errors(block: RefBlock, captions: set[str]) -> list[str]:
    errors: list[str] = []
    if block.kind == "formula" and not _has_latex(block):
        errors.append(f"{block.block_id} formula needs latex")
    if block.kind == "table" and block.table is None:
        errors.append(f"{block.block_id} table needs a structure")
    if block.kind == "figure" and block.caption_id is not None and block.caption_id not in captions:
        errors.append(f"{block.block_id} figure caption_id does not name a caption")
    if block.kind != "figure" and block.caption_id is not None:
        errors.append(f"{block.block_id} caption_id belongs on a figure")
    return errors


def _has_latex(block: RefBlock) -> bool:
    return bool(block.latex and block.latex.strip())


def load_reference(directory: Path) -> list[RefPage]:
    """Every page under ``directory/pages``, in PDF-page order. Refuses the first broken file."""
    pages_dir = directory / REFERENCE_PAGES_DIRNAME
    paths = sorted(pages_dir.glob("*.json")) if pages_dir.is_dir() else []
    if not paths:
        raise ValueError(f"{directory} has no {REFERENCE_PAGES_DIRNAME}/*.json reference pages")
    pages: list[RefPage] = []
    seen: dict[int, Path] = {}
    for path in paths:
        try:
            page = parse_reference_page(json.loads(path.read_text(encoding="utf-8")))
        except (ValueError, OSError) as exc:
            raise ValueError(f"{path}: {exc}") from exc
        prior = seen.get(page.pdf_page)
        if prior is not None:
            raise ValueError(f"{path}: pdf page {page.pdf_page} is also {prior.name}")
        seen[page.pdf_page] = path
        if page.page_class.strip() != page.page_class or not page.page_class.strip():
            raise ValueError(f"{path}: page_class is empty")
        pages.append(page)
    return sorted(pages, key=lambda page: page.pdf_page)


def require_formulas(pages: list[RefPage]) -> None:
    """Refuse formulas the scoring normalizer cannot parse."""
    from book_ocr.recovery.evaluation.metrics.formulas.fidelity import latex_parses

    errors = [
        f"pdf page {page.pdf_page} block {block.block_id} latex does not parse"
        for page in pages
        for block in page.blocks
        if block.kind == "formula" and not latex_parses(block.latex or "")
    ]
    if errors:
        raise ValueError("; ".join(errors))


def digest_pages(directory: Path) -> str:
    """Hash the ordered filenames and page file digests, including exact file bytes."""
    return digest_json({path.name: sha256_file(path) for path in sorted(directory.glob("*.json"))})


def verify_reference_digest(directory: Path, record: Path, source_sha256: str | None) -> None:
    """Bind a scoring run to the exact accepted reference and its source."""
    payload = PilotReferenceAcceptance.model_validate_json(record.read_bytes())
    if digest_pages(directory / REFERENCE_PAGES_DIRNAME) != payload.reference_sha256:
        raise ValueError(f"{directory} differs from the reference checksum in {record}")
    if source_sha256 is not None and source_sha256 != payload.source_sha256:
        raise ValueError(f"scoring run source checksum differs from {record}")
