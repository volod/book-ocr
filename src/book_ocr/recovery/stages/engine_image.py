"""The image an engine stage reads, the one-page PDF it hands the engine, and the way back.

A stage reads the original render, a kept variant, or, with `upright`, the original render
turned by the page's measured orientation: an exact quarter turn of the same pixels. Whatever
image is read, a PDF-reading engine (MinerU and Docling open `{pdf}`) receives that image as
its page. Handing it the source page would read pixels the boxes are not mapped from.
"""

from dataclasses import dataclass
from pathlib import Path

from book_ocr.contracts.preprocess import Transform
from book_ocr.recovery.preprocess.constants import ORIGINAL, VARIANTS_STAGE
from book_ocr.recovery.preprocess.images import read_pixels, write_png
from book_ocr.recovery.preprocess.variants.frames import engine_request, kept_transform
from book_ocr.recovery.preprocess.variants.geometry import rotate_upright
from book_ocr.recovery.preprocess.variants.maps import map_box
from book_ocr.recovery.preprocess.variants.records import affine_record
from book_ocr.recovery.recognition.engines.image import png_size
from book_ocr.recovery.recognition.engines.protocol import EngineRead, EngineRequest
from book_ocr.recovery.stages import StageContext
from book_ocr.recovery.stages.render import PAGE_IMAGE_FILENAME, RENDER_STAGE
from book_ocr.support.pdf import write_image_pdf, write_pdf_pages

# The stage parameter, and the per-page turn the stage resolves from `signals` and keys on.
UPRIGHT_PARAM = "upright"
UPRIGHT_TURN = "upright_deg"
_UPRIGHT_IMAGE = "upright.png"


@dataclass(frozen=True)
class PageImage:
    """The request an engine reads, and the map from its pixels to the render (None: same)."""

    request: EngineRequest
    transform: Transform | None
    render: Path


def page_image(ctx: StageContext, variant: str, pdf: Path, language: str | None) -> PageImage:
    """The image this page is read from. The original is turned upright when asked."""
    render = ctx.inputs[RENDER_STAGE] / PAGE_IMAGE_FILENAME
    turn = int(ctx.params.get(UPRIGHT_TURN) or 0)
    if variant == ORIGINAL and turn:
        turned, affine = rotate_upright(read_pixels(render), turn)
        image = ctx.work_dir / _UPRIGHT_IMAGE
        write_png(image, turned)
        request = EngineRequest(
            image=image,
            pdf=pdf,
            work_dir=ctx.work_dir,
            variant=variant,
            model=ctx.model,
            width=affine.width,
            height=affine.height,
            language=language,
        )
        return PageImage(request, affine_record(affine), render)
    variants = ctx.inputs.get(VARIANTS_STAGE)
    request = engine_request(render, variants, variant, pdf, ctx.work_dir, ctx.model, language)
    if variant == ORIGINAL or variants is None:
        return PageImage(request, None, render)
    return PageImage(request, kept_transform(variants, variant), render)


def write_page_pdf(ctx: StageContext, image: PageImage) -> None:
    """The source page for the render itself; otherwise the read image at the page's size."""
    target = image.request.pdf
    if image.transform is None:
        write_pdf_pages(ctx.document, (ctx.pdf_page,), target, compress=True)
        return
    rect = ctx.document[ctx.pdf_page - 1].rect
    render_width, _ = png_size(image.render)
    points_per_pixel = float(rect.width) / render_width
    write_image_pdf(
        image.request.image,
        target,
        image.request.width * points_per_pixel,
        image.request.height * points_per_pixel,
    )


def on_render(reading: EngineRead, image: PageImage) -> EngineRead:
    """`reading` with every box sent back into the render's pixel frame."""
    if image.transform is None:
        return reading
    width, height = png_size(image.render)
    blocks = [
        mapped
        for box in reading.blocks
        if (mapped := map_box(image.transform, box, width, height)) is not None
    ]
    return EngineRead(reading.engine, reading.model, reading.variant, reading.stage, tuple(blocks))


def discard_upright_image(work_dir: Path) -> None:
    """The turned image is the render's pixels; the committed stage keeps only the reading."""
    (work_dir / _UPRIGHT_IMAGE).unlink(missing_ok=True)
