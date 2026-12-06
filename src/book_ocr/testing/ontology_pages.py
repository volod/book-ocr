"""A six-page planted book for the source-grounded ontology and term candidates.

Page 1 is a chapter whose passages state relationships, an alias, a negation, a hedge, an
ambiguous use, and one statement with an unresolved reading. Pages 2 and 3 are a glossary with
aliases, senses, see and see-also entries, a shared acronym, an entry whose headword is
unresolved, and one whose definition is. Page 4 is an index with locators, a see line, a
see-also line, sub-entries, and a person-name heading. Pages 5 and 6 are an acronym list and
nomenclature. A layout engine returns every region; a line engine disputes selected readings.
No text is a real book's.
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
PAGES = 6
LAYOUT_ENGINE = "ontology-layout"
LINE_ENGINE = "ontology-reader"
_PAPER = 230
_TOP = 180
_STEP = 64
_FOLIO = (780.0, 1150.0, 860.0, 1185.0)

CHAPTER: tuple[str, ...] = (
    "A geostationary orbit is a type of circular orbit.",
    "A propulsion system consists of a thruster, a propellant tank, and a feed line.",
    "A Hohmann transfer is a manoeuvre between two coplanar orbits.",
    "A geostationary orbit is not a low Earth orbit.",
    "Station keeping may be a burden on the propellant budget.",
    "The bus is part of the spacecraft.",
    "A sun sensor is a type of attitude sensor.",
    "Low Earth orbit, also known as near-Earth orbit, hosts most crewed flights.",
    "The Fuel margin is defined as the propellant left at shutdown.",
    "Where $q$ is the dynamic pressure in the test.",
    "Pulse Timing Array (PTA) records the trigger.",
    "No matching expansion appears here (ZZZ).",
    "The team from Heliograph Bureau tested the Tether Guidance System.",
    "The Aurora Mission used the Pioneer Orbiter.",
    "The guide cites ISO 98765 and sets a threshold of 1.5 m/s. See page 3.",
    "Lag window persists, while lag windows and lag windowed values differ.",
)
GLOSSARY_ONE: tuple[str, ...] = (
    "Active cooling system (ACS): A loop that pumps coolant through a radiator.",
    "Apogee: The point of an orbit farthest from the Earth. See also Perigee.",
    "Attitude control system (ACS): The units that hold the spacecraft orientation.",
    "Attitude sensor: A sensor that measures orientation.",
    "Bus: 1. The platform that carries the payload of a spacecraft. "
    "2. A shared data line between units.",
    "Circular orbit: An orbit with zero eccentricity.",
    "Delta-v: See Velocity change.",
    "Dry mass: The mass of a spacecraft without propellant, 1200 kg.",
    "Feed line: A pipe that carries propellant to a thruster.",
    "Geostationary orbit (GEO): A circular orbit whose period equals one sidereal day. "
    "Also called Clarke orbit.",
    "Hohmann transfer: The two-burn transfer between coplanar circular orbits.",
    "Low Earth orbit (LEO): An orbit below 2000 km altitude. See also Geostationary orbit.",
)
GLOSSARY_TWO: tuple[str, ...] = (
    "Payload: See Mission load.",
    "Perigee: The point of an orbit nearest the Earth.",
    "Propellant tank: A vessel that stores propellant.",
    "Propulsion system: The set of units that produce thrust.",
    "Spacecraft: A vehicle built to operate in space.",
    "Sun sensor: A sensor that measures the direction of the Sun.",
    "Thruster: A unit that produces thrust.",
    "Transfer orbit: An orbit that joins two other orbits.",
    "Velocity change: The change in speed a manoeuvre needs.",
)
INDEX = (
    "apogee, 2\n"
    "Clarke orbit, see geostationary orbit\n"
    "GEO, 2\n"
    "geostationary orbit, 1, 2\n"
    "  period of, 2\n"
    "orbit, 1, 2. See also low Earth orbit\n"
    "sensor, 3\n"
    "  sun sensor, 3\n"
    "Vennick, Mira, 1"
)
ACRONYMS = ("DPI: Detector Pulse Integrator", "SVR -- Sun Vector Receiver")
SYMBOLS = (
    "q: Dynamic pressure, nominally 12 Pa.",
    "\u03bb: Wavelength.",
    "kg: kilogram",
    "m: Total mass.",
    "$n_p$: Number of pulses.",
)
# The line engine's alternative readings.
DISPUTES: dict[str, str] = {
    "A sun sensor is a type of attitude sensor.": "A sun sensor is a type of att1tude sensor.",
    "Dry mass: The mass of a spacecraft without propellant, 1200 kg.": (
        "Dry mass: The mass of a spacecraft without propellant, 1290 kg."
    ),
    "Transfer orbit: An orbit that joins two other orbits.": (
        "Trans1er orbit: An orbit that joins two other orbits."
    ),
}

# The planted gold. Keys are concept keys; a sense keeps its number.
CONCEPTS = frozenset(
    {
        "active cooling system",
        "apogee",
        "attitude control system",
        "attitude sensor",
        "bus#1",
        "bus#2",
        "circular orbit",
        "dry mass",
        "feed line",
        "geostationary orbit",
        "hohmann transfer",
        "low earth orbit",
        "orbit",
        "perigee",
        "propellant tank",
        "propulsion system",
        "sensor",
        "spacecraft",
        "sun sensor",
        "thruster",
        "velocity change",
    }
)
ALIASES = frozenset(
    {
        ("geostationary orbit", "GEO"),
        ("geostationary orbit", "Clarke orbit"),
        ("low earth orbit", "LEO"),
        ("low earth orbit", "near-Earth orbit"),
        ("velocity change", "Delta-v"),
    }
)
RELATIONSHIPS = frozenset(
    {
        ("broader", "geostationary orbit", "circular orbit"),
        ("part-of", "thruster", "propulsion system"),
        ("part-of", "propellant tank", "propulsion system"),
        ("part-of", "feed line", "propulsion system"),
        ("related", "apogee", "perigee"),
        ("related", "geostationary orbit", "low earth orbit"),
        ("related", "low earth orbit", "orbit"),
        ("index-subentry", "sun sensor", "sensor"),
    }
)
# kind, reason, and the printed words the proposal is about.
PROPOSALS = frozenset(
    {
        ("concept", "unresolved-text", "orbit"),
        ("definition", "unresolved-text", "kg"),
        ("alias", "ungrounded-endpoint", "Payload"),
        ("alias", "ambiguous-alias", "ACS"),
        ("relationship", "ungrounded-endpoint", "manoeuvre"),
        ("relationship", "ambiguous-term", "bus"),
        ("relationship", "unresolved-text", "sun sensor"),
    }
)
# Definitions the glossary prints, by concept key.
DEFINITIONS: dict[str, str] = {
    "apogee": "The point of an orbit farthest from the Earth.",
    "bus#1": "The platform that carries the payload of a spacecraft.",
    "bus#2": "A shared data line between units.",
    "geostationary orbit": "A circular orbit whose period equals one sidereal day.",
    "low earth orbit": "An orbit below 2000 km altitude.",
}

Region = tuple[str, float, float, float, float, str]


def layout() -> dict[int, tuple[Region, ...]]:
    """Every page's regions in reading order, with a folio in the outer corner."""
    pages = {
        1: (_heading("1 Orbits and Systems"), *_column(CHAPTER)),
        2: (_heading("Glossary"), *_column(GLOSSARY_ONE)),
        3: _column(GLOSSARY_TWO),
        4: (_heading("Index"), ("body", 40.0, 180.0, 860.0, 700.0, INDEX)),
        5: (_heading("List of Acronyms"), *_column(ACRONYMS)),
        6: (_heading("Nomenclature"), *_column(SYMBOLS)),
    }
    return {page: (*regions, ("body", *_FOLIO, str(page))) for page, regions in pages.items()}


def _heading(text: str) -> Region:
    return ("heading", 40.0, 110.0, 860.0, 150.0, text)


def _column(texts: tuple[str, ...]) -> tuple[Region, ...]:
    return tuple(
        ("body", 40.0, float(_TOP + _STEP * row), 860.0, float(_TOP + _STEP * row + 50), text)
        for row, text in enumerate(texts)
    )


def ontology_pdf(path: Path) -> Path:
    """Flat one-image pages; the engines supply the text."""
    import pymupdf

    with pymupdf.open() as document:
        for _number in range(1, PAGES + 1):
            image = np.full((HEIGHT, WIDTH), _PAPER, dtype=np.uint8)
            page = document.new_page(width=WIDTH, height=HEIGHT)
            pixels = pymupdf.Pixmap(pymupdf.csGRAY, WIDTH, HEIGHT, image.tobytes(), False)
            page.insert_image(page.rect, pixmap=pixels)
        document.save(path, garbage=3, deflate=True, no_new_id=True)
    return path


def ontology_stages() -> tuple[BookStageSpec, ...]:
    """Render, the layout reading, the disagreeing line reading, blocks, and resolve."""
    primary = {"primary": {"stage": "layout", "engine": LAYOUT_ENGINE, "variant": "original"}}
    return (
        BookStageSpec(name="render"),
        BookStageSpec(name="layout", params={"engine": LAYOUT_ENGINE}),
        BookStageSpec(name="ocr", params={"engine": LINE_ENGINE}),
        BookStageSpec(name="blocks"),
        BookStageSpec(name="resolve", params=primary),
    )


def ontology_registry() -> StageRegistry:
    engines = AdapterRegistry(
        (OntologyPlant(LAYOUT_ENGINE, "layout"), OntologyPlant(LINE_ENGINE, "ocr"))
    )
    return StageRegistry((RenderStage(), *recognition_stages(engines), ResolveStage()))


def ontology_run(pdf: Path, out: Path) -> Path:
    """Run the planted book and return the run directory."""
    request = RunRequest(source=pdf, pages=f"1-{PAGES}", stages=ontology_stages())
    return start_run(request, out, ontology_registry()).run_dir


class OntologyPlant:
    """The layout engine returns every region; the line engine reads only the disputed ones."""

    def __init__(self, engine_id: str, stage: str) -> None:
        self.engine_id = engine_id
        self.stages: tuple[str, ...] = (stage,)

    def available(self) -> None:
        return None

    def open(self) -> None:
        return None

    def close(self) -> None:
        return None

    def read(self, request: EngineRequest, stage: str) -> EngineRead:
        page = int(request.image.parent.parent.name[1:])
        scale_x, scale_y = request.width / WIDTH, request.height / HEIGHT
        found: list[Proposed] = []
        for order, (kind, x0, y0, x1, y1, text) in enumerate(layout().get(page, ())):
            reading = text if self.engine_id == LAYOUT_ENGINE else DISPUTES.get(text)
            if reading is None:
                continue
            box = (x0 * scale_x, y0 * scale_y, x1 * scale_x, y1 * scale_y)
            found.append(Proposed(kind, order, *box, reading, None))
        return EngineRead(self.engine_id, "planted-1", request.variant, stage, tuple(found))
