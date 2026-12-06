"""Choose the figure assets a vault embeds.

Each asset is one drawing: the pieces of a split figure, the printed caption
when the page makes that association, and a crop from the best geometric
variant. Repeated badges and isolated specks stay out of ``assets/``.
"""

from collections.abc import Sequence
from pathlib import Path

from book_ocr.contracts.structure import DocumentStructure, NumberedItem
from book_ocr.recovery.document.assets.boxes import Box, from_region, pixel_box
from book_ocr.recovery.document.assets.captions import assign_proximity, caption_in_crop
from book_ocr.recovery.document.assets.constants import REASON_NOISE, REASON_ORNAMENT
from book_ocr.recovery.document.assets.crop import crop_figure, padded_figure
from book_ocr.recovery.document.assets.printed import assign_printed
from book_ocr.recovery.document.assets.record import figure_record, figure_row, rejected_row
from book_ocr.recovery.document.assets.select import drop_noise, group_pieces, repeated_ornament_ids
from book_ocr.recovery.document.assets.types import FigureGroup, FigureRender, Piece, piece_key
from book_ocr.recovery.pipeline.cache import page_dir
from book_ocr.recovery.publication.vault.file_names import vault_names
from book_ocr.recovery.publication.vault.names import figure_asset
from book_ocr.recovery.publication.vault.notes.segment import Span
from book_ocr.recovery.publication.vault.publish import Asset, Crop
from book_ocr.recovery.publication.vault.types import BookLoad, RenderBlock
from book_ocr.recovery.recognition.hybrid import HYBRID_STAGE
from book_ocr.recovery.recognition.hybrid.geometry import asset_name


def figure_assets(spans: list[Span], loaded: BookLoad, book: str, run_dir: Path) -> FigureRender:
    """Assets, caption blocks, suppressed blocks, ornament relabels, and the region record."""
    pieces, captions = _collect(spans, book, loaded.structure)
    groups, ornaments, noise = select_figures(pieces, captions, loaded.structure.inventory)
    paths: dict[str, str] = {}
    blobs: dict[str, Asset] = {}
    caption_blocks: dict[str, RenderBlock] = {}
    suppressed: set[str] = set()
    rows: list[dict[str, object]] = []
    for group in groups:
        _emit(
            group, groups, captions, loaded, run_dir, paths, blobs, caption_blocks, suppressed, rows
        )
    rejected = _rejected(pieces, ornaments, noise)
    record = figure_record(rows, rejected)
    labelled = ornaments | noise
    return FigureRender(
        paths, blobs, caption_blocks, frozenset(suppressed), frozenset(labelled), record
    )


def select_figures(
    pieces: list[Piece], captions: list[RenderBlock], inventory: Sequence[NumberedItem]
) -> tuple[list[FigureGroup], set[str], set[str]]:
    """The drawings the vault embeds, and the ids it drops as ornaments and as noise.

    Each group carries the printed number and the caption it is associated with. Nothing here
    crops, so the resolved score reads the same association the vault prints.
    """
    ornaments = repeated_ornament_ids(pieces)
    kept = [piece for piece in pieces if piece.block.block_id not in ornaments]
    assign_printed(kept, captions, inventory)
    groups = group_pieces(kept)
    assign_proximity(groups, captions)
    groups, noise = drop_noise(groups)
    return groups, ornaments, noise


def caption_links(
    blocks: Sequence[RenderBlock], inventory: Sequence[NumberedItem]
) -> dict[str, str]:
    """Figure block id to the caption block id the vault prints under that drawing."""
    pieces: list[Piece] = []
    captions: list[RenderBlock] = []
    for block in blocks:
        _take(pieces, captions, block, "", "")
    groups, _ornaments, _noise = select_figures(_ordered(pieces), _by_order(captions), inventory)
    return {group.primary.block_id: group.caption_id for group in groups if group.caption_id}


def _collect(
    spans: list[Span], book: str, structure: DocumentStructure
) -> tuple[list[Piece], list[RenderBlock]]:
    names = vault_names(structure)
    pieces: list[Piece] = []
    captions: list[RenderBlock] = []
    for span in spans:
        for block in span.blocks:
            chapter = names.asset_folder(span.node, block.pdf_page)
            _take(pieces, captions, block, chapter, names.page_stem(block.pdf_page, block.page_id))
    return _ordered(pieces), _by_order(captions)


def _ordered(pieces: list[Piece]) -> list[Piece]:
    return sorted(pieces, key=piece_key)


def _by_order(captions: list[RenderBlock]) -> list[RenderBlock]:
    return sorted(
        captions,
        key=lambda block: (block.pdf_page, block.reading_order, block.ordinal, block.block_id),
    )


def _take(
    pieces: list[Piece],
    captions: list[RenderBlock],
    block: RenderBlock,
    chapter: str,
    page_stem: str,
) -> None:
    if block.failed or block.region is None:
        return
    if block.kind == "figure":
        pieces.append(Piece(block, chapter, page_stem))
    elif block.kind == "caption":
        captions.append(block)


def _emit(
    group: FigureGroup,
    groups: list[FigureGroup],
    captions: list[RenderBlock],
    loaded: BookLoad,
    run_dir: Path,
    paths: dict[str, str],
    blobs: dict[str, Asset],
    caption_blocks: dict[str, RenderBlock],
    suppressed: set[str],
    rows: list[dict[str, object]],
) -> None:
    region = group.primary.region
    if region is None:
        return
    caption = caption_in_crop(group, captions)
    caption_box = from_region(caption.region) if caption is not None and caption.region else None
    box = padded_figure(
        group.union, region.width, region.height, caption_box, _others(group, groups)
    )
    cropped = _native_asset(group, run_dir) or crop_figure(
        run_dir, group.primary.page_id, loaded.images.get(group.primary.pdf_page), box
    )
    if cropped is None:
        return
    image, variant, recorded = cropped
    _store(
        group, image, variant, recorded, captions, paths, blobs, caption_blocks, suppressed, rows
    )


def _native_asset(
    group: FigureGroup, run_dir: Path
) -> tuple[Path, str, tuple[int, int, int, int]] | None:
    region = group.primary.region
    if region is None or len(group.pieces) != 1:
        return None
    pixels = pixel_box(group.union, region.width, region.height)
    name = asset_name(group.union, region.width, region.height)
    if pixels is None or name is None:
        return None
    path = page_dir(run_dir, group.primary.page_id) / HYBRID_STAGE / name
    return (path, "native-image", pixels) if path.is_file() else None


def _store(
    group: FigureGroup,
    image: Crop | Path,
    variant: str,
    recorded: tuple[int, int, int, int],
    captions: list[RenderBlock],
    paths: dict[str, str],
    blobs: dict[str, Asset],
    caption_blocks: dict[str, RenderBlock],
    suppressed: set[str],
    rows: list[dict[str, object]],
) -> None:
    number = group.number or ""
    rel = figure_asset(
        group.pieces[0].chapter,
        group.pieces[0].page_stem,
        group.primary.reading_order,
        "figure",
        number,
    )
    paths[group.primary.block_id] = rel
    blobs[rel] = image
    caption = _caption_block(group.caption_id, captions)
    if caption is not None:
        caption_blocks[group.primary.block_id] = caption
    if group.caption_id:
        suppressed.add(group.caption_id)
    for piece in group.pieces[1:]:
        if not piece.block.marks:
            suppressed.add(piece.block.block_id)
    rows.append(figure_row(group, rel, variant, recorded))


def _caption_block(caption_id: str | None, captions: list[RenderBlock]) -> RenderBlock | None:
    """The caption block, printed as its passage so an open span keeps its marker."""
    if not caption_id:
        return None
    for block in captions:
        if block.block_id == caption_id:
            return block
    return None


def _others(group: FigureGroup, groups: list[FigureGroup]) -> list[Box]:
    page = group.primary.pdf_page
    return [item.union for item in groups if item is not group and item.primary.pdf_page == page]


def _rejected(pieces: list[Piece], ornaments: set[str], noise: set[str]) -> list[dict[str, object]]:
    rows: list[dict[str, object]] = []
    for piece in pieces:
        block_id = piece.block.block_id
        if block_id in ornaments:
            rows.append(rejected_row(piece.block, REASON_ORNAMENT))
        elif block_id in noise:
            rows.append(rejected_row(piece.block, REASON_NOISE))
    return rows
