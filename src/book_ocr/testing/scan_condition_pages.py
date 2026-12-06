"""A sixteen-page planted book whose scan holds five pages twice and lacks three printed pages.

PDF 1 is a contents page listing four chapters. PDF 2-6 are printed pp. 1-5 (chapters 1 and 2);
PDF 7-11 repeat PDF 2-6, folios and all; PDF 12-16 are printed pp. 9-13 (chapter 4). Printed
pp. 6-8 are not in the scan, and the contents lists chapter 3 on p. 7, inside them: the shape
of the development target, where the scan repeats a run and the book continues after a gap.
A five-page repeat is too short for the folio chain to take a break for it, so the copies stay
unnumbered and the gap follows p. 5 (PDF 6). A layout engine returns every region; no text is a
real book's.
"""

from pathlib import Path

import numpy as np

from book_ocr.contracts.projection import LOCAL_ONLY
from book_ocr.contracts.run import BookStageSpec
from book_ocr.knowledge_package.build import write_package
from book_ocr.recovery.document.structure.build import build_structure
from book_ocr.recovery.pipeline.config import RunRequest
from book_ocr.recovery.pipeline.runner import start_run
from book_ocr.recovery.recognition.engines.protocol import EngineRead, EngineRequest, Proposed
from book_ocr.recovery.recognition.engines.registry import AdapterRegistry
from book_ocr.recovery.review.build import build_review_queue
from book_ocr.recovery.stages import StageRegistry
from book_ocr.recovery.stages.recognize import recognition_stages
from book_ocr.recovery.stages.render import RenderStage
from book_ocr.recovery.stages.resolve import ResolveStage

WIDTH = 900
HEIGHT = 1200
PAGES = 16
ENGINE = "condition-plant"
FIXTURE_NAME = "scan-condition"
_PAPER = 230
_FOLIO = (780.0, 1160.0, 860.0, 1192.0)
_BODY = (40.0, 200.0, 860.0, 900.0)
_HEADING = (40.0, 110.0, 860.0, 150.0)

# The planted defects, as the record must name them: each copy with its first copy, and the gap.
REPEATED: dict[int, int] = {copy: copy - 5 for copy in range(7, 12)}
GAP_PDF = 12
GAP_BEFORE_PDF = 6
GAP_PRINTED = (6, 8)
GAP_CHAPTER = "3 Power"
GAP_CHAPTER_PRINTED = 7

CONTENTS = (
    "Contents",
    "1 Orbits .... 1",
    "2 Thrust .... 3",
    "3 Power .... 7",
    "4 Thermal .... 9",
)
# PDF page to its heading (or none), its passage, and its printed number.
_PAGES: dict[int, tuple[str, str, int]] = {
    2: (
        "1 Orbits",
        "An orbit is the path a spacecraft follows around a larger body under gravity alone. "
        "The shape of that path depends on the speed the vehicle carries at a given height, and "
        "a slower craft falls into a tighter ellipse while a faster one climbs to a wider one "
        "before it returns.",
        1,
    ),
    3: (
        "",
        "The period of a circular orbit grows with its radius, so a low satellite circles the "
        "planet many times a day while a distant one may take a full day or more. Mission "
        "planners choose the height first and then derive the period, the ground track, and "
        "the coverage it allows.",
        2,
    ),
    4: (
        "2 Thrust",
        "Thrust comes from throwing mass backward at high speed, and a rocket engine does this "
        "by burning propellant in a chamber and expanding the hot gas through a nozzle. The "
        "force grows with the mass flow and with the exhaust speed, which the nozzle shape and "
        "the chamber pressure set together.",
        3,
    ),
    5: (
        "",
        "Specific impulse measures how much thrust each unit of propellant buys over time, "
        "and a higher value means a lighter tank for the same manoeuvre. Chemical engines trade "
        "a modest impulse for very high thrust, while electric thrusters reach a far higher "
        "impulse at a small fraction of that force.",
        4,
    ),
    6: (
        "",
        "Staging drops empty tanks and spent engines on the way up, so the remaining vehicle "
        "no longer carries dead weight. Each stage is sized for its own share of the climb, "
        "and the gain from shedding mass usually outweighs the cost of the extra separation "
        "hardware and its checks.",
        5,
    ),
    12: (
        "4 Thermal",
        "Thermal control keeps every unit inside the temperature range it was qualified for. "
        "A spacecraft gains heat from the sun, from the planet below, and from its own "
        "electronics, and it loses heat only by radiation, so the designer balances coatings, "
        "insulation, and radiators across each orbit.",
        9,
    ),
    13: (
        "",
        "Radiators reject waste heat to deep space from surfaces that face away from the sun. "
        "Their area follows from the power to reject and the temperature they run at, and "
        "heat pipes or pumped loops carry the heat to them from the units that make it during "
        "every phase of the mission.",
        10,
    ),
    14: (
        "",
        "Heaters guard the cold side of the budget when a craft passes into shadow or idles "
        "with its electronics switched off. Thermostats or software switch them on at a set "
        "point, and their power draw is booked against the batteries for the longest eclipse "
        "the orbit can impose.",
        11,
    ),
    15: (
        "",
        "Multilayer insulation wraps tanks and boxes in thin reflective sheets held apart by a "
        "light mesh. Few watts leak through a well made blanket, yet seams, vents, and cable "
        "exits spoil it quickly, so the layout of every penetration is drawn and checked before "
        "the blankets are cut.",
        12,
    ),
    16: (
        "",
        "Thermal tests in a vacuum chamber confirm the model before launch. Lamps or shrouds "
        "simulate the sun and cold space, sensors log each unit over the hot and cold cases, "
        "and the model is tuned until its predictions sit within a few degrees of what the "
        "chamber measured.",
        13,
    ),
}
Region = tuple[str, float, float, float, float, str]


def layout() -> dict[int, tuple[Region, ...]]:
    """Every page's regions in reading order; the repeated pages carry their first copy's."""
    pages: dict[int, tuple[Region, ...]] = {
        1: tuple(_contents_line(row, text) for row, text in enumerate(CONTENTS)),
    }
    for pdf, (heading, text, printed) in _PAGES.items():
        head = (("heading", *_HEADING, heading),) if heading else ()
        pages[pdf] = (*head, ("body", *_BODY, text), ("body", *_FOLIO, str(printed)))
    for copy, first in REPEATED.items():
        pages[copy] = pages[first]
    return dict(sorted(pages.items()))


def _contents_line(row: int, text: str) -> Region:
    kind = "heading" if row == 0 else "body"
    top = 110.0 + 70.0 * row
    return (kind, 40.0, top, 860.0, top + 40.0, text)


def condition_pdf(path: Path) -> Path:
    """Flat one-image pages; the engine supplies the text."""
    import pymupdf

    with pymupdf.open() as document:
        for _number in range(1, PAGES + 1):
            image = np.full((HEIGHT, WIDTH), _PAPER, dtype=np.uint8)
            page = document.new_page(width=WIDTH, height=HEIGHT)
            pixels = pymupdf.Pixmap(pymupdf.csGRAY, WIDTH, HEIGHT, image.tobytes(), False)
            page.insert_image(page.rect, pixmap=pixels)
        document.save(path, garbage=3, deflate=True, no_new_id=True)
    return path


def condition_run(root: Path) -> Path:
    """Recover, structure, and queue the planted book under ``root``; return the run."""
    library = root / "library"
    library.mkdir(parents=True, exist_ok=True)
    pdf = condition_pdf(library / f"{FIXTURE_NAME}.pdf")
    primary = {"primary": {"stage": "layout", "engine": ENGINE, "variant": "original"}}
    stages = (
        BookStageSpec(name="render"),
        BookStageSpec(name="layout", params={"engine": ENGINE}),
        BookStageSpec(name="blocks"),
        BookStageSpec(name="resolve", params=primary),
    )
    request = RunRequest(source=pdf, pages=f"1-{PAGES}", stages=stages)
    run = start_run(request, root / "runs", condition_registry()).run_dir
    build_structure(run)
    build_review_queue(run)
    return run


def condition_registry() -> StageRegistry:
    """Render, the planted layout reading, blocks, and resolve; also what a resume needs."""
    engines = AdapterRegistry((ConditionPlant(),))
    return StageRegistry((RenderStage(), *recognition_stages(engines), ResolveStage()))


def write_condition_package(root: Path, *, licence: str = LOCAL_ONLY, archive: bool = True) -> Path:
    """Write the planted book's package under ``root`` and return its path.

    ``archive`` writes `package/scan-condition.zip`; otherwise the directory
    `package/scan-condition`.
    """
    name = f"{FIXTURE_NAME}.zip" if archive else FIXTURE_NAME
    run = condition_run(root)
    return write_package(run, root / "package" / name, licence, language="en").path


class ConditionPlant:
    """A layout engine that returns the planted regions of the page it is handed."""

    engine_id: str = ENGINE
    stages: tuple[str, ...] = ("layout",)

    def available(self) -> None:
        return None

    def open(self) -> None:
        return None

    def close(self) -> None:
        return None

    def read(self, request: EngineRequest, stage: str) -> EngineRead:
        page = int(request.image.parent.parent.name[1:])
        scale_x, scale_y = request.width / WIDTH, request.height / HEIGHT
        found = tuple(
            Proposed(
                kind, order, x0 * scale_x, y0 * scale_y, x1 * scale_x, y1 * scale_y, text, None
            )
            for order, (kind, x0, y0, x1, y1, text) in enumerate(layout().get(page, ()))
        )
        return EngineRead(self.engine_id, "planted-1", request.variant, stage, found)
