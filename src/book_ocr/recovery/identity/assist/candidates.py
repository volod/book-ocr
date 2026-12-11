"""The candidate pages an agent reads for the fields, and one digest over what they show.

The candidates are the pages the local method reads fields from: the front matter and the last
PDF pages, including a page whose text was not recovered at all, since its image may still show
the title. The digest covers the source, and each page's number, image, and recovered text, so a
review decision that rewrites a candidate page makes an earlier proposal stale. Writing the set
copies each image and text into `identity/pages/`, a folder an operator can hand over whole.
"""

import shutil
from dataclasses import dataclass
from pathlib import Path

from book_ocr.recovery.identity.constants import IDENTITY_DIRNAME, PAGES_DIRNAME
from book_ocr.recovery.identity.fields.pages import FieldPage, candidate_pages, field_pages
from book_ocr.recovery.pipeline.cache import digest_json
from book_ocr.recovery.pipeline.ranges import page_id
from book_ocr.recovery.publication.vault.types import BookLoad
from book_ocr.support.fsutil import atomic_write_text, sha256_file

NO_TEXT = "(no text was recovered on this page)"
_OWNED_SUFFIXES = frozenset({".png", ".txt"})


@dataclass(frozen=True, slots=True)
class Candidate:
    """One candidate page: where its image and recovered text are, and the text itself."""

    pdf_page: int
    printed: str | None
    front: bool
    image: Path | None
    text_file: Path
    page: FieldPage | None

    @property
    def text(self) -> str:
        return self.page.text if self.page is not None else ""


@dataclass(frozen=True, slots=True)
class CandidateSet:
    pages: tuple[Candidate, ...]
    digest: str

    def numbers(self) -> frozenset[int]:
        return frozenset(page.pdf_page for page in self.pages)

    def text_page(self, pdf_page: int) -> FieldPage | None:
        """The page's readable text, or None when it is no candidate or holds none."""
        return next((c.page for c in self.pages if c.pdf_page == pdf_page), None)


def pages_dir(run_dir: Path) -> Path:
    return run_dir / IDENTITY_DIRNAME / PAGES_DIRNAME


def candidate_set(run_dir: Path, loaded: BookLoad, *, write: bool = False) -> CandidateSet:
    """The candidate pages and their digest; with ``write``, their files in `identity/pages/`."""
    front, back = candidate_pages(loaded)
    texts = {page.pdf_page: page for page in field_pages(loaded)}
    printed = {page.pdf_page: page.printed for page in loaded.structure.pages}
    count = loaded.config.source.page_count
    folder = pages_dir(run_dir.resolve())  # the prompt names absolute paths
    found: list[Candidate] = []
    rows: list[list[object]] = []
    for pdf_page in sorted(front | back):
        pid = page_id(pdf_page, count)
        source = loaded.images.get(pdf_page)
        image = source if source is not None and source.is_file() else None
        candidate = Candidate(
            pdf_page=pdf_page,
            printed=printed.get(pdf_page),
            front=pdf_page in front,
            image=folder / f"{pid}.png" if image is not None else None,
            text_file=folder / f"{pid}.txt",
            page=texts.get(pdf_page),
        )
        found.append(candidate)
        rows.append([pdf_page, sha256_file(image) if image else "", candidate.text])
        if write:
            _write_page(candidate, image)
    if write:
        _prune(folder, found)
    digest = digest_json({"source": loaded.config.source.sha256, "pages": rows})
    return CandidateSet(tuple(found), digest)


def _write_page(candidate: Candidate, image: Path | None) -> None:
    atomic_write_text(candidate.text_file, (candidate.text or NO_TEXT) + "\n")
    target = candidate.image
    if image is None or target is None:
        return
    if not target.is_file() or sha256_file(target) != sha256_file(image):
        partial = target.with_suffix(target.suffix + ".partial")
        shutil.copyfile(image, partial)
        partial.replace(target)


def _prune(folder: Path, kept: list[Candidate]) -> None:
    """Remove page files of an earlier candidate set, so the folder holds this set alone."""
    wanted = {c.text_file.name for c in kept} | {c.image.name for c in kept if c.image}
    for path in folder.iterdir():
        if path.suffix in _OWNED_SUFFIXES and path.name not in wanted:
            path.unlink()
