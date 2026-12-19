"""Build the offline comparison reader from the same candidates as the merge."""

import csv
import io
import json
import re
from collections import Counter
from dataclasses import asdict, dataclass
from pathlib import Path

from book_ocr.contracts.multiscan import (
    ComparisonSlot,
    MergedPage,
    MergePlan,
    ScanComparison,
    SlotCandidate,
)
from book_ocr.recovery.multiscan.release.reading import angle, parts
from book_ocr.recovery.pipeline.ranges import page_id
from book_ocr.recovery.publication.vault.types import BookLoad, RenderBlock
from book_ocr.recovery.resolve.io import read_resolved
from book_ocr.support.fsutil import sha256_file


@dataclass
class Candidate:
    scan: int
    name: str
    img: str
    turn: int
    t: list[str]


def _numbers(c: Candidate) -> Counter[str]:
    return Counter(
        re.findall(
            r"[-+]?\d+(?:[.,]\d+)*",
            re.sub("<[^>]*>", " ", " ".join(t for t in c.t if "<table" in t.lower())),
        )
    )


def _candidate(
    row: SlotCandidate,
    folder: Path,
    total: int,
    files: dict[str, Path | bytes],
    selected: tuple[Path, list[str], str] | None,
) -> Candidate:
    pid = page_id(row.pdf_page, total)
    directory = folder / "pages" / pid
    image = directory / "render/page.png"
    name = f"Scan {row.scan + 1} PDF {row.pdf_page}"
    key = f"Reader/scans/{row.scan + 1}-{pid}.png"
    if selected:
        source, texts, _ = selected
        if sha256_file(source) != sha256_file(image):
            raise ValueError(f"Selected image mismatch for {name}")
        name += " (selected)"
    else:
        texts = [b.text for b in read_resolved(directory / "resolved.json").blocks if b.text]
    url = key.removeprefix("Reader/")
    if not selected or not selected[2]:
        files[key] = image
    else:
        url = "../" + selected[2]
    return Candidate(row.scan, name, url, angle(directory), texts)


def reader(
    plan: MergePlan,
    comparison: ScanComparison,
    book: BookLoad,
    blocks: dict[int, list[RenderBlock]],
    edits: Counter[int],
    files: dict[str, Path | bytes],
) -> int:
    folders = {i.scan: Path(i.run_dir) for i in plan.inputs}
    counts = {s.scan: s.pdf_pages for s in comparison.scans}
    rows = io.StringIO()
    writer = csv.writer(rows)
    writer.writerow(
        [
            "Merged PDF",
            "Printed",
            "Source scan",
            "Source PDF",
            "Other candidates",
            "Edits",
            "Table numbers differ",
        ]
    )
    images = _image_lookup(files)
    pages = []
    for n, (p, slot) in enumerate(zip(plan.pages, comparison.slots, strict=True), 1):
        ordered = _ordered(p, slot, n)
        winner = ordered[0]
        selected = (
            book.images[n],
            [t for b in blocks[n] for t in parts(b)],
            images.get(sha256_file(book.images[n]), ""),
        )
        choices = [
            _candidate(c, folders[c.scan], counts[c.scan], files, selected if i == 0 else None)
            for i, c in enumerate(ordered)
        ]
        entry = _entry(p, choices, winner, edits[n])
        pages.append(entry)
        delta = bool(entry["delta"])
        writer.writerow(
            [
                n,
                p.printed,
                p.scan + 1,
                p.pdf_page,
                " | ".join(c.name for c in choices[1:]),
                edits[n],
                delta,
            ]
        )
    files["Evidence/page-map.csv"] = rows.getvalue().encode()
    files["Reader/index.html"] = Path(__file__).with_name("reader.html")
    files["Reader/pages.js"] = (
        f"const digest={json.dumps(plan.merged_sha256)}, pages={json.dumps(pages)};".encode()
    )
    return sum(bool(p["delta"]) for p in pages)


def _entry(
    p: MergedPage, choices: list[Candidate], winner: SlotCandidate, count: int
) -> dict[str, object]:
    numbers = _numbers(choices[0])
    delta = any(_numbers(other) != numbers for other in choices[1:])
    single = len({c.scan for c in choices}) == 1
    flags = list(winner.defects)
    if count:
        flags.append(f"Corrections: {count}")
    if single:
        flags.append("One source")
    if winner.uncertain or winner.failed:
        flags.append("Check reading")
    return dict(
        n=p.merged_page,
        f=p.printed,
        c=[asdict(c) for c in choices],
        reason=p.reason,
        issue=" / ".join(flags),
        focus=bool(flags or delta),
        single=single,
        audit=bool(count),
        delta="Table numbers differ between readings." if delta else "",
        table=any("<table" in t.lower() for t in choices[0].t),
    )


def _ordered(p: MergedPage, slot: ComparisonSlot, n: int) -> list[SlotCandidate]:
    if slot.winner >= len(slot.candidates):
        raise ValueError("Invalid winning candidate")
    winner = slot.candidates[slot.winner]
    if (p.merged_page, p.slot_id, p.scan, p.pdf_page) != (
        n,
        slot.slot_id,
        winner.scan,
        winner.pdf_page,
    ):
        raise ValueError(f"Inconsistent merge at PDF {n}")
    ordered = [winner] + [c for i, c in enumerate(slot.candidates) if i != slot.winner]
    return ordered


def _image_lookup(files: dict[str, Path | bytes]) -> dict[str, str]:
    """Reuse identical vault PNGs by digest instead of archiving a second copy."""
    return {
        sha256_file(v): k
        for k, v in files.items()
        if k.startswith("Vault/source/pages/") and isinstance(v, Path)
    }
