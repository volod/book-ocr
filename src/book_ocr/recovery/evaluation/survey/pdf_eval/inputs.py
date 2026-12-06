"""Validate and stage exact PDF inputs, with the coordinate frame for each reading."""

import json
from dataclasses import dataclass
from pathlib import Path

from book_ocr.contracts.classes import PilotSelection
from book_ocr.recovery.evaluation.compare.campaign.lane_config import pilot_pages, require_source
from book_ocr.recovery.pipeline.inventory import inventory_page, open_pdf, render_dpi
from book_ocr.recovery.pipeline.ranges import page_id
from book_ocr.support.fsutil import atomic_write_text
from book_ocr.support.pdf import write_pdf_pages
from book_ocr.testing.pdf_recognition import HEIGHT_PT, WIDTH_PT, write_controls


@dataclass(frozen=True)
class EvalPage:
    id: str
    pdf: Path
    number: int
    width: int
    height: int
    dpi: int
    embedded_chars: int
    page_class: str | None = None

    def request(self, destination: Path) -> dict[str, object]:
        return {
            "id": self.id,
            "pdf": str(self.pdf),
            "out": str(destination / f"{self.id}.json"),
        }

    def manifest_row(self) -> dict[str, object]:
        return {
            "id": self.id,
            "pdf_page": self.number,
            "width": self.width,
            "height": self.height,
            "dpi": self.dpi,
            "embedded_chars": self.embedded_chars,
            "page_class": self.page_class,
        }


def write_json(path: Path, value: object) -> None:
    atomic_write_text(path, json.dumps(value, ensure_ascii=True, indent=2) + "\n")


def checked_pilot(source: Path, pilot: Path) -> PilotSelection:
    selection = PilotSelection.model_validate_json(pilot.read_text(encoding="ascii"))
    require_source(source, selection)
    numbers = pilot_pages(selection)
    with open_pdf(source) as doc:
        if len(numbers) != selection.size or max(numbers, default=0) > doc.page_count:
            raise ValueError("pilot size or PDF page range does not match the source")
        for entry in selection.pages:
            if entry.page_id != page_id(entry.pdf_page, doc.page_count):
                raise ValueError(
                    f"pilot page ID {entry.page_id!r} disagrees with page {entry.pdf_page}"
                )
    return selection


def materialize(
    source: Path, selection: PilotSelection, directory: Path
) -> tuple[list[EvalPage], list[EvalPage], EvalPage]:
    """Control frames are at 72 dpi. Pilot frames match standalone native rendering."""
    controls = []
    for name, path in write_controls(directory / "controls").items():
        with open_pdf(path) as doc:
            chars = inventory_page(doc, 1).embedded_text_chars
        controls.append(EvalPage(name, path, 1, WIDTH_PT, HEIGHT_PT, 72, chars))
    pilot_dir = directory / "pilot"
    pilot_dir.mkdir()
    pages = []
    with open_pdf(source) as doc:
        for entry in sorted(selection.pages, key=lambda row: row.pdf_page):
            number = entry.pdf_page
            inventory = inventory_page(doc, number)
            dpi = render_dpi(inventory, "native")
            frame = (doc[number - 1].rect * (dpi / 72)).irect
            path = pilot_dir / f"{entry.page_id}.pdf"
            write_pdf_pages(doc, [number], path, compress=True, stable_id=True)
            pages.append(
                EvalPage(
                    entry.page_id,
                    path,
                    number,
                    frame.width,
                    frame.height,
                    dpi,
                    inventory.embedded_text_chars,
                    entry.represents,
                )
            )
        subset = pilot_dir / "subset.pdf"
        write_pdf_pages(doc, (page.number for page in pages), subset, compress=True, stable_id=True)
    batch = EvalPage("subset", subset, 0, 0, 0, 0, sum(p.embedded_chars for p in pages))
    return controls, pages, batch
