"""A synthetic edition scanned twice: a worn scan and a clean one, with known ground truth.

The edition is a cover, a contents page, and printed pp. 1-10. The worn scan keeps the cover,
holds printed pp. 3-4 twice, and its pp. 2 and 7 read at low confidence. The clean scan starts at
the contents page and lacks printed p. 9; with ``complete`` it also holds the cover and p. 9.
The cover is the title page (title, subtitle, author, publisher), and p. 10 ends with a colophon
(title, copyright year, edition, ISBN), so a scan without the cover still names its edition. A
scan with id ``SECOND`` shows the next edition: the same text under another year, edition, and
ISBN. Each page image carries a binary code for its scan, its edition page, and its condition,
and the planted engine reads only that code, so a reading is a function of the page image as a
real engine's is, and two scans of one page never share a cached reading. No text is a real
book's.
"""

import random
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from book_ocr.contracts.run import BookStageSpec
from book_ocr.recovery.document.structure.build import build_structure
from book_ocr.recovery.pipeline.config import RunRequest
from book_ocr.recovery.pipeline.runner import start_run
from book_ocr.recovery.preprocess.images import read_grey
from book_ocr.recovery.recognition.engines.protocol import EngineRead, EngineRequest, Proposed
from book_ocr.recovery.recognition.engines.registry import AdapterRegistry
from book_ocr.recovery.review.build import build_review_queue
from book_ocr.recovery.stages import StageRegistry
from book_ocr.recovery.stages.recognize import recognition_stages
from book_ocr.recovery.stages.render import RenderStage
from book_ocr.recovery.stages.resolve import ResolveStage
from book_ocr.testing.imprint import IMPRINT, SECOND_IMPRINT, Imprint, colophon, title_page

WIDTH = 600
HEIGHT = 800
ENGINE = "multiscan-plant"
WORN = 1
CLEAN = 2
# A scan of the next edition: the same text, another year, edition, and ISBN.
SECOND = 3


def imprint_of(scan: int) -> Imprint:
    """The imprint a scan's title page and colophon print."""
    return SECOND_IMPRINT if scan == SECOND else IMPRINT


LOW_CONFIDENCE = 0.5
_PAPER = 232
_INK = 20
_BITS = 12
_CELL = 12
_CODE_TOP = 20
_LOW_BIT = 1 << (_BITS - 1)
_SCAN_SHIFT = 8
_BODY = (40.0, 140.0, 560.0, 700.0)
_HEADING = (40.0, 80.0, 560.0, 120.0)
_FOLIO = (500.0, 760.0, 560.0, 790.0)
# The last page's text ends higher, and its colophon sits above the folio band.
_LAST_BODY = (40.0, 140.0, 560.0, 520.0)
_COLOPHON = (40.0, 540.0, 560.0, 640.0)
_VOCABULARY = (
    "orbit thrust power thermal antenna battery radiator panel attitude sensor wheel nozzle "
    "propellant tank valve harness bus payload ground station link budget margin mass "
    "volume coverage eclipse sunlight shadow heater blanket louver coating sample spectrum "
    "telemetry command uplink downlink clock memory processor software checkout vacuum "
    "chamber vibration shock launch fairing adapter deploy boom mast hinge latch spring "
    "damper gyroscope magnet torquer star tracker horizon beacon frequency"
)

_WORDS = tuple(_VOCABULARY.split(" "))
COVER = "cover"
CONTENTS = "contents"
CHAPTERS = {1: "1 Orbits", 4: "2 Thrust", 7: "3 Power", 9: "4 Thermal"}
EDITION: tuple[str, ...] = (COVER, CONTENTS, *(str(number) for number in range(1, 11)))


@dataclass(frozen=True, slots=True)
class ScanPage:
    """One page of a generated scan: the edition page it shows and whether it reads poorly."""

    page: str
    low: bool = False


def worn_layout() -> tuple[ScanPage, ...]:
    """Cover, contents, pp. 1-4, pp. 3-4 again, pp. 5-10; pp. 2 and 7 read at low confidence."""
    pages = [ScanPage(COVER), ScanPage(CONTENTS)]
    pages += [ScanPage(str(n), low=n in {2, 7}) for n in (1, 2, 3, 4, 3, 4, 5, 6, 7, 8, 9, 10)]
    return tuple(pages)


def clean_layout(*, complete: bool = False) -> tuple[ScanPage, ...]:
    """Contents and pp. 1-8 and 10; with ``complete``, the cover first and p. 9 too."""
    numbers = range(1, 11) if complete else (*range(1, 9), 10)
    cover = (ScanPage(COVER),) if complete else ()
    return (*cover, ScanPage(CONTENTS), *(ScanPage(str(n)) for n in numbers))


def page_text(page: str) -> str:
    """The planted body text of one edition page; the cover's is its title."""
    if page == COVER:
        return IMPRINT.title
    if page == CONTENTS:
        return " ".join(f"{title} .... {number}" for number, title in CHAPTERS.items())
    rng = random.Random(f"edition-page-{page}")
    return " ".join(rng.choice(_WORDS) for _ in range(60)) + "."


def write_scan(path: Path, scan: int, layout: tuple[ScanPage, ...]) -> Path:
    """One image per page, each carrying its code."""
    import pymupdf

    path.parent.mkdir(parents=True, exist_ok=True)
    with pymupdf.open() as document:
        for item in layout:
            image = code_image(_code(scan, item))
            page = document.new_page(width=WIDTH, height=HEIGHT)
            pixmap = pymupdf.Pixmap(pymupdf.csGRAY, WIDTH, HEIGHT, image.tobytes(), False)
            page.insert_image(page.rect, pixmap=pixmap)
        document.save(path, garbage=3, deflate=True, no_new_id=True)
    return path


def recover_scan(root: Path, name: str, scan: int, layout: tuple[ScanPage, ...]) -> Path:
    """Write the scan under ``root/<name>``, recover, structure, and queue it; return the run."""
    pdf = write_scan(root / name / "library" / f"{name}.pdf", scan, layout)
    request = RunRequest(source=pdf, pages="1-", stages=stage_specs())
    run = start_run(request, root / name / "runs", multiscan_registry()).run_dir
    build_structure(run)
    build_review_queue(run)
    return run


def stage_specs() -> tuple[BookStageSpec, ...]:
    primary = {"primary": {"stage": "layout", "engine": ENGINE, "variant": "original"}}
    return (
        BookStageSpec(name="render"),
        BookStageSpec(name="layout", params={"engine": ENGINE}),
        BookStageSpec(name="blocks"),
        BookStageSpec(name="resolve", params=primary),
    )


def multiscan_registry() -> StageRegistry:
    """Render, the planted layout reading, blocks, and resolve."""
    engines = AdapterRegistry((MultiScanPlant(),))
    return StageRegistry((RenderStage(), *recognition_stages(engines), ResolveStage()))


def _code(scan: int, item: ScanPage) -> int:
    return (scan << _SCAN_SHIFT) | EDITION.index(item.page) | (_LOW_BIT if item.low else 0)


def code_image(code: int) -> np.ndarray:
    """A blank page image carrying ``code`` as a row of ink cells."""
    image = np.full((HEIGHT, WIDTH), _PAPER, dtype=np.uint8)
    for bit in range(_BITS):
        if code >> bit & 1:
            left = 20 + bit * 2 * _CELL
            image[_CODE_TOP : _CODE_TOP + _CELL, left : left + _CELL] = _INK
    return image


def read_code(image: np.ndarray) -> int:
    """The code a rendered page image carries."""
    scale_y, scale_x = image.shape[0] / HEIGHT, image.shape[1] / WIDTH
    code = 0
    for bit in range(_BITS):
        y = int((_CODE_TOP + _CELL / 2) * scale_y)
        x = int((20 + bit * 2 * _CELL + _CELL / 2) * scale_x)
        if image[y, x] < (_PAPER + _INK) // 2:
            code |= 1 << bit
    return code


def decode(image: np.ndarray) -> tuple[int, str, bool]:
    """(scan, edition page, low confidence) from a rendered page image."""
    code = read_code(image)
    return code >> _SCAN_SHIFT & 0x7, EDITION[code & 0xFF], bool(code & _LOW_BIT)


def planted_regions(page: str, scan: int = WORN) -> tuple[tuple[str, tuple[float, ...], str], ...]:
    """The regions the engine returns for one edition page of one scan, in reading order."""
    imprint = imprint_of(scan)
    if page == COVER:
        return title_page(imprint)
    regions: list[tuple[str, tuple[float, ...], str]] = []
    if page == CONTENTS:
        regions.append(("heading", _HEADING, "Contents"))
    elif page.isdigit() and int(page) in CHAPTERS:
        regions.append(("heading", _HEADING, CHAPTERS[int(page)]))
    if page == EDITION[-1]:
        regions.append(("body", _LAST_BODY, page_text(page)))
        regions.append(("body", _COLOPHON, colophon(imprint)))
    else:
        regions.append(("body", _BODY, page_text(page)))
    if page.isdigit():
        regions.append(("body", _FOLIO, page))
    return tuple(regions)


class MultiScanPlant:
    """A layout engine that reads the page code and returns that page's planted regions."""

    engine_id: str = ENGINE
    stages: tuple[str, ...] = ("layout",)

    def available(self) -> None:
        return None

    def open(self) -> None:
        return None

    def close(self) -> None:
        return None

    def read(self, request: EngineRequest, stage: str) -> EngineRead:
        scan, page, low = decode(read_grey(request.image))
        scale_x, scale_y = request.width / WIDTH, request.height / HEIGHT
        found = tuple(
            Proposed(
                kind,
                order,
                box[0] * scale_x,
                box[1] * scale_y,
                box[2] * scale_x,
                box[3] * scale_y,
                text,
                LOW_CONFIDENCE if low and kind == "body" and len(text) > 8 else 0.99,
            )
            for order, (kind, box, text) in enumerate(planted_regions(page, scan))
        )
        return EngineRead(self.engine_id, "planted-1", request.variant, stage, found)
