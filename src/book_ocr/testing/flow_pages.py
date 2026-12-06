"""Three planted pages that break passages every way the flow builder must repair.

Page 1 has two columns, page 2 three, and page 3 one. A passage is broken by a
figure, a column, an aside, a table, and a page. Table 1-1 is cited after it is
printed, Table 1-2 on the page before it is printed, and Figure 1-2 is never
cited. Zeta stops mid-sentence and the next column opens with a capital, so
that join is ambiguous. A layout engine returns the regions; no text is a real
book's, and the page pixels are flat paper with ink only inside the figures.
"""

from pathlib import Path

import numpy as np

from book_ocr.contracts.run import BookStageSpec
from book_ocr.recovery.pipeline.config import RunRequest
from book_ocr.recovery.pipeline.runner import start_run
from book_ocr.recovery.recognition.engines.protocol import EngineRead, EngineRequest, Proposed
from book_ocr.recovery.recognition.engines.registry import AdapterRegistry
from book_ocr.recovery.stages import StageRegistry
from book_ocr.recovery.stages.recognize import recognition_stages
from book_ocr.recovery.stages.render import RenderStage
from book_ocr.recovery.stages.resolve import ResolveStage

WIDTH = 900
HEIGHT = 1200
PAGES = 3
ENGINE = "flow-plant"
_PAPER = 230
_INK = 40

# kind, x0, y0, x1, y1, text. Each page lists its regions in reading order.
Row = tuple[str, float, float, float, float, str]
LAYOUT: dict[int, tuple[Row, ...]] = {
    1: (
        ("heading", 40, 30, 860, 70, "1 Planted Flow"),
        ("body", 40, 100, 430, 180, "Alpha passage opens the planted chapter and runs"),
        ("figure", 60, 190, 410, 400, ""),
        ("caption", 40, 410, 430, 440, "Figure 1-1. Planted transfer sketch."),
        ("body", 40, 450, 430, 500, "past the figure without a break."),
        ("body", 40, 1000, 430, 1100, "Beta passage reaches the foot of the left column and"),
        ("body", 470, 100, 860, 160, "carries on at the head of the right column."),
        ("table", 470, 180, 860, 320, "mass | 12"),
        ("caption", 470, 330, 860, 360, "Table 1-1. Planted masses."),
        ("body", 470, 380, 860, 440, "Gamma passage meets a boxed aside and"),
        ("unknown", 490, 450, 840, 520, "ASIDE Keep the margin."),
        ("body", 470, 530, 860, 600, "resumes below it. Table 1-1 lists the masses."),
        ("figure", 490, 640, 840, 840, ""),
        ("caption", 470, 850, 860, 880, "Figure 1-2. Planted uncited sketch."),
        ("body", 470, 900, 860, 980, "Delta passage closes the page and cites Table 1-2."),
    ),
    2: (
        ("body", 40, 100, 290, 200, "Epsilon passage starts in the first column and"),
        ("table", 40, 220, 290, 380, "load | 40"),
        ("caption", 40, 390, 290, 420, "Table 1-2. Planted loads."),
        ("body", 40, 430, 290, 500, "goes on after the table in the same column."),
        ("body", 40, 1000, 290, 1100, "Zeta passage runs to the foot of the first column and"),
        ("body", 320, 100, 570, 180, "Eta passage begins here with a capital."),
        ("body", 320, 1000, 570, 1100, "Theta passage reaches the foot of the middle column and"),
        ("body", 600, 100, 850, 180, "steps into the third column before it ends the page"),
    ),
    3: (
        ("body", 40, 100, 430, 220, "and finishes on the next page."),
        ("body", 40, 320, 430, 440, "Iota passage stands alone."),
    ),
}

# Every passage as the reader should meet it: one paragraph each.
PASSAGES: dict[str, str] = {
    "alpha": "Alpha passage opens the planted chapter and runs past the figure without a break.",
    "beta": "Beta passage reaches the foot of the left column and carries on at the head of the "
    "right column.",
    "gamma": "Gamma passage meets a boxed aside and resumes below it. Table 1-1 lists the masses.",
    "delta": "Delta passage closes the page and cites Table 1-2.",
    "epsilon": "Epsilon passage starts in the first column and goes on after the table in the "
    "same column.",
    "zeta": "Zeta passage runs to the foot of the first column and",
    "eta": "Eta passage begins here with a capital.",
    "theta": "Theta passage reaches the foot of the middle column and steps into the third column "
    "before it ends the page and finishes on the next page.",
    "iota": "Iota passage stands alone.",
}


def flow_pdf(path: Path) -> Path:
    """The three pages as one-image scans with ink only inside the planted figures."""
    import pymupdf

    with pymupdf.open() as document:
        for number in range(1, PAGES + 1):
            image = np.full((HEIGHT, WIDTH), _PAPER, dtype=np.uint8)
            for kind, x0, y0, x1, y1, _text in LAYOUT[number]:
                if kind == "figure":
                    image[int(y0) + 20 : int(y1) - 20, int(x0) + 20 : int(x1) - 20] = _INK
            page = document.new_page(width=WIDTH, height=HEIGHT)
            pixels = pymupdf.Pixmap(pymupdf.csGRAY, WIDTH, HEIGHT, image.tobytes(), False)
            page.insert_image(page.rect, pixmap=pixels)
        document.save(path, garbage=3, deflate=True, no_new_id=True)
    return path


def flow_stages() -> tuple[BookStageSpec, ...]:
    """Render, one layout reading, blocks, and resolve."""
    primary = {"primary": {"stage": "layout", "engine": ENGINE, "variant": "original"}}
    return (
        BookStageSpec(name="render"),
        BookStageSpec(name="layout", params={"engine": ENGINE}),
        BookStageSpec(name="blocks"),
        BookStageSpec(name="resolve", params=primary),
    )


def flow_registry() -> StageRegistry:
    """The stages above with the planted layout engine."""
    engines = AdapterRegistry((FlowPlant(),))
    return StageRegistry((RenderStage(), *recognition_stages(engines), ResolveStage()))


def flow_run(pdf: Path, out: Path) -> Path:
    """Run the planted pages and return the run directory."""
    request = RunRequest(source=pdf, pages=f"1-{PAGES}", stages=flow_stages())
    return start_run(request, out, flow_registry()).run_dir


class FlowPlant:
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
        scale_x = request.width / WIDTH
        scale_y = request.height / HEIGHT
        found = tuple(
            Proposed(
                kind, order, x0 * scale_x, y0 * scale_y, x1 * scale_x, y1 * scale_y, text, None
            )
            for order, (kind, x0, y0, x1, y1, text) in enumerate(LAYOUT.get(page, ()))
        )
        return EngineRead(self.engine_id, "planted-1", request.variant, stage, found)
