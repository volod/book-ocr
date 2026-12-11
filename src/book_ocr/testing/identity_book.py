"""Synthetic books with planted front matter, scanned with known gaps, repeats, and misreadings.

A planted book has a title page, a copyright page with an ISBN, an edition statement, and a
catalog record, a contents page, and body pages of generated text in one script, with running
headers that print the book title on even pages. Each page image carries a code for its book
variant and page, and the planted engine reads only that code. No text is a real book's.
"""

import random
from collections.abc import Mapping
from dataclasses import dataclass, field, replace
from pathlib import Path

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
from book_ocr.testing.identity_text import book_pages, vocabulary
from book_ocr.testing.multiscan import HEIGHT, WIDTH, code_image, read_code

ENGINE = "identity-plant"
FRONT_PAGES = 3  # title, copyright, contents
_BOOK_SHIFT = 8
_PAGE_MASK = 0xFF
_BOOK_MASK = 0x7
Box = tuple[float, float, float, float]
Region = tuple[str, Box, str]
_HEADER: Box = (40.0, 40.0, 560.0, 60.0)
_HEADING: Box = (40.0, 80.0, 560.0, 120.0)
_BODY: Box = (40.0, 140.0, 560.0, 700.0)
_NOTE: Box = (40.0, 710.0, 560.0, 740.0)
_FOLIO: Box = (500.0, 776.0, 560.0, 792.0)  # below the contents band
LINE_WORDS = 12


@dataclass(frozen=True, slots=True)
class PlantedBook:
    """One planted edition and how a scan of it reads."""

    script: str
    title: str
    subtitle: str
    creators: tuple[str, ...]
    editors_label: str
    year: str
    edition: str
    publisher: str
    isbn: str
    record: str
    header: str
    chapters: Mapping[int, str]
    body_pages: int = 30
    per_page: int = 300
    vocabulary_size: int = 1200
    text_seed: int = 1
    vocabulary_seed: int = 1
    changed_every: int = 0
    misread: float = 0.0
    notes: Mapping[int, str] = field(default_factory=dict)  # a note under a body page

    def page_count(self) -> int:
        return FRONT_PAGES + self.body_pages

    def regions(self, index: int) -> tuple[Region, ...]:
        """The planted regions of one page, in reading order."""
        if index == 0:
            return self._title_page()
        if index == 1:
            return self._copyright_page()
        if index == 2:
            lines = "\n".join(f"{t} .... {n}" for n, t in sorted(self.chapters.items()))
            return (("heading", _HEADING, "Contents"), ("body", _BODY, lines))
        return self._body_page(index - FRONT_PAGES + 1)

    def _title_page(self) -> tuple[Region, ...]:
        names = "\n".join(self.creators)
        regions: list[Region] = [
            ("heading", (60.0, 150.0, 540.0, 210.0), self.title),
            ("heading", (60.0, 230.0, 540.0, 260.0), self.subtitle),
            ("body", (60.0, 400.0, 540.0, 400.0 + 20.0 * len(self.creators)), names),
        ]
        if self.editors_label:
            regions.append(("body", (60.0, 460.0, 540.0, 480.0), self.editors_label))
        regions.append(("body", (60.0, 700.0, 540.0, 720.0), self.publisher))
        return tuple(regions)

    def _copyright_page(self) -> tuple[Region, ...]:
        lines = (
            f"Copyright (c) {self.year} {self.publisher}. All rights reserved.",
            self.edition,
            f"ISBN {self.isbn}",
            self.record,
        )
        return tuple(
            ("body", (40.0, 100.0 + 60.0 * i, 560.0, 140.0 + 60.0 * i), line)
            for i, line in enumerate(lines)
            if line
        )

    def _body_page(self, printed: int) -> tuple[Region, ...]:
        regions: list[Region] = []
        chapter = max(n for n in self.chapters if n <= printed)
        header = self.header if printed % 2 == 0 else self.chapters[chapter]
        regions.append(("running-header", _HEADER, header))
        if printed in self.chapters:
            regions.append(("heading", _HEADING, self.chapters[printed]))
        regions.append(("body", _BODY, self.text(printed)))
        if printed in self.notes:
            regions.append(("footnote", _NOTE, self.notes[printed]))
        regions.append(("body", _FOLIO, str(printed)))
        return tuple(regions)

    def text(self, printed: int) -> str:
        """The body text of one printed page as this scan reads it."""
        vocab = vocabulary(self.script, self.vocabulary_size, self.vocabulary_seed)
        texts = book_pages(vocab, self.body_pages, self.per_page, self.text_seed)
        text = texts[printed - 1]
        if self.changed_every and printed % self.changed_every == 0:
            text = book_pages(vocab, 1, self.per_page, self.text_seed * 7919 + printed)[0]
        return _lines(_misread(text, self.misread, f"{self.text_seed}-{self.misread}-{printed}"))


def latin_book(**changes: object) -> PlantedBook:
    """A Latin-script edition with editors, an edition statement, and a CIP record."""
    book = PlantedBook(
        script="latin",
        title="Lunar Relay Station Design",
        subtitle="A Field Guide",
        creators=("Ada Example", "Ben Sample"),
        editors_label="Editors",
        year="2019",
        edition="Second edition",
        publisher="Orbit House Press",
        isbn="978-1-23456-789-7",
        record=("Lunar relay station design : a field guide / edited by Ada Example, Ben Sample."),
        header="Lunar Relay Station Design",
        chapters={1: "1 Orbits", 11: "2 Thrust", 21: "3 Power"},
    )
    return replace(book, **changes)  # type: ignore[arg-type]


def cyrillic_book() -> PlantedBook:
    """A Cyrillic-script edition with a Ukrainian-style catalog description."""
    return PlantedBook(
        script="cyrillic",
        title="\u041e\u0441\u043d\u043e\u0432\u0438 \u0442\u0435\u0445\u043d\u0456\u043a\u0438",
        subtitle="\u041f\u043e\u0441\u0456\u0431\u043d\u0438\u043a",
        creators=(
            "\u041f\u0435\u0442\u0440\u043e \u0406\u0432\u0430\u043d\u0435\u043d\u043a\u043e",
        ),
        editors_label="",
        year="2015",
        edition="2-\u0433\u0435 \u0432\u0438\u0434\u0430\u043d\u043d\u044f",
        publisher="\u0412\u0438\u0434\u0430\u0432\u043d\u0438\u0446\u0442\u0432\u043e \u041e\u0440\u0431\u0456\u0442\u0430",
        isbn="978-0-306-40615-7",
        record="",
        header="\u041e\u0441\u043d\u043e\u0432\u0438 \u0442\u0435\u0445\u043d\u0456\u043a\u0438",
        chapters={
            1: "1 \u041e\u0440\u0431\u0456\u0442\u0438",
            11: "2 \u0422\u044f\u0433\u0430",
            21: "3 \u0416\u0438\u0432\u043b\u0435\u043d\u043d\u044f",
        },
        text_seed=11,
        vocabulary_seed=11,
    )


def han_book() -> PlantedBook:
    """A Han-script edition: no spaces between words, names without letter case."""
    return PlantedBook(
        script="han",
        title="\u592a\u7a7a\u4e2d\u7ee7\u7ad9\u8bbe\u8ba1",
        subtitle="\u5b9e\u7528\u6307\u5357",
        creators=("\u738b\u5c0f\u660e",),
        editors_label="",
        year="2020",
        edition="",
        publisher="\u8f68\u9053\u51fa\u7248\u793e Press",
        isbn="9780804429573",
        record="",
        header="\u592a\u7a7a\u4e2d\u7ee7\u7ad9\u8bbe\u8ba1",
        chapters={1: "1 \u8f68\u9053", 11: "2 \u63a8\u529b", 21: "3 \u7535\u6e90"},
        text_seed=21,
        vocabulary_seed=21,
    )


def layout(book: PlantedBook, *, front: bool = True, repeat: tuple[int, ...] = ()) -> list[int]:
    """Page indexes of a scan: all pages, or without the title and copyright pages, with the
    printed pages in ``repeat`` held twice."""
    indexes = (
        list(range(book.page_count())) if front else [2, *range(FRONT_PAGES, book.page_count())]
    )
    out: list[int] = []
    for index in indexes:
        out.append(index)
        if index >= FRONT_PAGES and index - FRONT_PAGES + 1 in repeat:
            out.append(index)
    return out


def chapter_pages(book: PlantedBook, first: int, last: int) -> list[int]:
    """Page indexes of printed pages ``first``-``last`` only: a fragment."""
    return [FRONT_PAGES + printed - 1 for printed in range(first, last + 1)]


def recover_book(
    root: Path, name: str, books: Mapping[int, PlantedBook], book_id: int, pages: list[int]
) -> Path:
    """Write the scan, recover, structure, and queue it; return the run directory."""
    pdf = _write_scan(root / name / "library" / f"{name}.pdf", book_id, pages)
    request = RunRequest(source=pdf, pages="1-", stages=stage_specs())
    run = start_run(request, root / name / "runs", identity_registry(books)).run_dir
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


def identity_registry(books: Mapping[int, PlantedBook]) -> StageRegistry:
    engines = AdapterRegistry((IdentityPlant(books),))
    return StageRegistry((RenderStage(), *recognition_stages(engines), ResolveStage()))


def _write_scan(path: Path, book_id: int, pages: list[int]) -> Path:
    import pymupdf

    path.parent.mkdir(parents=True, exist_ok=True)
    with pymupdf.open() as document:
        for index in pages:
            image = code_image(book_id << _BOOK_SHIFT | index)
            page = document.new_page(width=WIDTH, height=HEIGHT)
            pixmap = pymupdf.Pixmap(pymupdf.csGRAY, WIDTH, HEIGHT, image.tobytes(), False)
            page.insert_image(page.rect, pixmap=pixmap)
        document.save(path, garbage=3, deflate=True, no_new_id=True)
    return path


def _lines(text: str) -> str:
    """Break a page's text into printed lines, as a recognizer reads them."""
    if " " not in text:
        step = LINE_WORDS * 3
        return "\n".join(text[i : i + step] for i in range(0, len(text), step))
    found = text.split(" ")
    return "\n".join(" ".join(found[i : i + LINE_WORDS]) for i in range(0, len(found), LINE_WORDS))


def _misread(text: str, rate: float, seed: str) -> str:
    if rate <= 0:
        return text
    rng = random.Random(seed)
    spaced = " " in text
    units = text.split(" ") if spaced else list(text)
    out = []
    for unit in units:
        if unit and rng.random() < rate:
            index = rng.randrange(len(unit))
            unit = unit[:index] + chr(ord(unit[index]) + 1) + unit[index + 1 :]
        out.append(unit)
    return (" " if spaced else "").join(out)


class IdentityPlant:
    """A layout engine that reads the page code and returns that page's planted regions."""

    engine_id: str = ENGINE
    stages: tuple[str, ...] = ("layout",)

    def __init__(self, books: Mapping[int, PlantedBook]) -> None:
        self._books = dict(books)

    def available(self) -> None:
        return None

    def open(self) -> None:
        return None

    def close(self) -> None:
        return None

    def read(self, request: EngineRequest, stage: str) -> EngineRead:
        code = read_code(read_grey(request.image))
        book = self._books[code >> _BOOK_SHIFT & _BOOK_MASK]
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
                0.99,
            )
            for order, (kind, box, text) in enumerate(book.regions(code & _PAGE_MASK))
        )
        return EngineRead(self.engine_id, "planted-1", request.variant, stage, found)
