"""The seeded page sample an approval verifies, and the text files a reviewer compares.

A third of the sample is the pages with the most uncertain spans, a third the merged pages a
comparison decided by quality (none for a single scan), and the rest a seeded draw from the pages
with content. The seed defaults to one derived from the run id, so a rerun draws the same pages.
"""

import hashlib
import random
from pathlib import Path

from book_ocr.contracts.scan_approval import SamplePage, SampleReason
from book_ocr.recovery.multiscan.approval.artifacts import SAMPLE_DIRNAME, approval_dir
from book_ocr.recovery.multiscan.plan import merge_plan_of, read_plan
from book_ocr.recovery.multiscan.profile import PageProfile, ScanProfile
from book_ocr.recovery.pipeline.cache import digest_json, page_dir
from book_ocr.recovery.pipeline.ranges import page_id
from book_ocr.recovery.stages.render import PAGE_IMAGE_FILENAME, RENDER_STAGE
from book_ocr.support.fsutil import atomic_write_text

DEFAULT_SAMPLE_SIZE = 8
_EMPTY_TEXT = "(no content text was recovered on this page)\n"


def default_seed(run_id: str) -> int:
    return int(hashlib.sha256(run_id.encode("utf-8")).hexdigest()[:8], 16)


def draw_sample(
    profile: ScanProfile, size: int, seed: int, *, disagreements: set[int] | None = None
) -> list[SamplePage]:
    """Pick the sample, write each page's text under `approval/sample/`, and list both files."""
    chosen: dict[int, SampleReason] = {}
    third = max(1, size // 3)
    worst = sorted(
        (p for p in profile.pages if p.uncertain), key=lambda p: (-p.uncertain, p.pdf_page)
    )
    for page in worst[:third]:
        chosen[page.pdf_page] = "worst"
    for pdf_page in _decided_pages(profile.run_dir)[:third]:
        chosen.setdefault(pdf_page, "disagreed")
    rest = [p.pdf_page for p in profile.pages if p.words and p.pdf_page not in chosen]
    for pdf_page in random.Random(seed).sample(rest, min(len(rest), max(0, size - len(chosen)))):
        chosen[pdf_page] = "random"
    for number in disagreements or ():
        chosen.setdefault(number, "disagreed")
    by_page = {page.pdf_page: page for page in profile.pages}
    return [_sample_page(profile, by_page[pdf], why) for pdf, why in sorted(chosen.items())]


def sample_digest(sample: list[SamplePage]) -> str:
    """One digest over the sampled pages and the text each one shows the reviewer."""
    rows = [
        [page.pdf_page, page.why, Path(page.text).read_text(encoding="utf-8")] for page in sample
    ]
    return digest_json(rows)


def _decided_pages(run_dir: Path) -> list[int]:
    path = merge_plan_of(run_dir)
    if path is None:
        return []
    plan = read_plan(path)
    return [page.merged_page for page in plan.pages if not page.reason.startswith(("tie", "only"))]


def _sample_page(profile: ScanProfile, page: PageProfile, why: SampleReason) -> SamplePage:
    pid = page_id(page.pdf_page, profile.config.source.page_count)
    image = page_dir(profile.run_dir, pid) / RENDER_STAGE / PAGE_IMAGE_FILENAME
    text = approval_dir(profile.run_dir) / SAMPLE_DIRNAME / f"{pid}.txt"
    atomic_write_text(text, (page.text + "\n") if page.text else _EMPTY_TEXT)
    return SamplePage(
        pdf_page=page.pdf_page, printed=page.printed, why=why, image=str(image), text=str(text)
    )
