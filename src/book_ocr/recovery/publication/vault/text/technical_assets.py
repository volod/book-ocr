"""Page crops a formula or a table keeps beside its rendered form."""

from pathlib import Path

from book_ocr.recovery.publication.vault.file_names import VaultNames, vault_names
from book_ocr.recovery.publication.vault.names import figure_asset
from book_ocr.recovery.publication.vault.notes.segment import Span
from book_ocr.recovery.publication.vault.publish import Asset, Crop
from book_ocr.recovery.publication.vault.types import BookLoad, RenderBlock
from book_ocr.recovery.recognition.engines.image import png_size
from book_ocr.recovery.review.constants import CROP_PADDING_PX
from book_ocr.recovery.review.crops import padded_box

Paths = dict[str, str]


def technical_assets(
    spans: list[Span], loaded: BookLoad, book: str
) -> tuple[Paths, Paths, Paths, dict[str, Asset]]:
    """Formula crops, unfaithful table images, disputed-cell crops, and their bytes."""
    names = vault_names(loaded.structure)
    formulas: Paths = {}
    images: Paths = {}
    evidence: Paths = {}
    blobs: dict[str, Asset] = {}
    for span in spans:
        for block in span.blocks:
            chapter = names.asset_folder(span.node, block.pdf_page)
            _one(block, chapter, names, loaded, formulas, images, evidence, blobs)
    return formulas, images, evidence, blobs


def _one(
    block: RenderBlock,
    chapter: str,
    names: VaultNames,
    loaded: BookLoad,
    formulas: Paths,
    images: Paths,
    evidence: Paths,
    blobs: dict[str, Asset],
) -> None:
    image = loaded.images.get(block.pdf_page)
    if block.region is None or image is None:
        return
    page = block.pdf_page
    if block.formula_crop:
        crop = names.crop(page, block.page_id, block.block_id, "formula")
        _put(formulas, blobs, block, image, crop, CROP_PADDING_PX)
    if block.table_image:
        stem = names.page_stem(page, block.page_id)
        _put(
            images, blobs, block, image, figure_asset(chapter, stem, block.ordinal, "table", ""), 0
        )
    if block.table_evidence:
        crop = names.crop(page, block.page_id, block.block_id, "table")
        _put(evidence, blobs, block, image, crop, CROP_PADDING_PX)


def _put(
    paths: Paths,
    blobs: dict[str, Asset],
    block: RenderBlock,
    image: Path,
    rel: str,
    padding: int,
) -> None:
    if block.region is None:
        return
    width, height = png_size(image)
    box = padded_box(block.region, (height, width), padding)
    if box is None:
        return
    paths[block.block_id] = rel
    blobs[rel] = Crop(image, box)
