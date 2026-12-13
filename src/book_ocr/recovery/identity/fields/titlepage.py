"""The title page: the sparse front page with the largest heading, and what else it prints.

The title is the largest heading on a front-matter page of few words, with the headings of the
same size directly below it joined on. It is used only when confirmed: the same words recur on
another candidate page, in a running header, or in a structured record. When a cover has the
largest heading, a matching leaf with a publisher supplies the title-page fields. A standalone
editor credit governs the names that follow it. Affiliation and series lines are skipped.
"""

import re
from dataclasses import dataclass

from book_ocr.recovery.identity.fields.names import (
    looks_like_name,
    names_editors,
    split_names,
    strip_roles,
)
from book_ocr.recovery.identity.fields.pages import FieldPage
from book_ocr.recovery.identity.words import words
from book_ocr.recovery.publication.vault.types import RenderBlock

TITLE_PAGE_WORDS = 80
SAME_SIZE = 0.8
TITLE_TO_CREDIT_SIZE = 1.5
CONFIRM_WORDS = 4
MAX_SUBTITLE_WORDS = 15
_PUBLISHER = re.compile(
    r"\b(press|publishing|publishers?|verlag|\u00e9ditions|editora|editorial|wydawnictwo|"
    r"\u0432\u0438\u0434\u0430\u0432\u043d\u0438\u0446\u0442\u0432\u043e|\u0438\u0437\u0434\u0430\u0442\u0435\u043b\u044c\u0441\u0442\u0432\u043e|books|inc\.?|ltd\.?|llc|gmbh)\b",
    re.IGNORECASE,
)
_AFFILIATION = re.compile(
    r"\b(?:centre|center|college|department|institute|laborator(?:y|ies)|library|university)\b",
    re.IGNORECASE,
)
_SENTENCE = re.compile(r"(?<=[.;])\s+")
_MARK = re.compile(r"^\s*(?:copyright|\(c\)|\u00a9|\s|[0-9,\u2013-])*", re.IGNORECASE)


@dataclass(frozen=True, slots=True)
class TitlePage:
    """The title page's title, subtitle, name lines, and publisher line, with their blocks."""

    page: FieldPage
    title: str
    title_block: RenderBlock
    subtitle: str
    names: list[tuple[str, bool, RenderBlock]]
    publisher: tuple[str, RenderBlock] | None


def find_title_page(pages: list[FieldPage], contents: set[int]) -> TitlePage | None:
    """The title page, or None when no sparse front page has a heading."""
    candidates: list[tuple[float, TitlePage]] = []
    for page in pages:
        if not page.front or page.pdf_page in contents or page.word_count > TITLE_PAGE_WORDS:
            continue
        candidate = _title_candidate(page)
        if candidate is not None:
            candidates.append((_size(candidate.title_block), candidate))
    if not candidates:
        return None
    ranked = sorted(candidates, key=lambda item: item[0], reverse=True)
    best = ranked[0][1]
    return best if best.publisher is not None else _matching_imprint(best, ranked[1:])


def _matching_imprint(best: TitlePage, alternatives: list[tuple[float, TitlePage]]) -> TitlePage:
    title = words(f"{best.title} {best.subtitle}")
    return next(
        (
            candidate
            for _, candidate in alternatives
            if candidate.publisher is not None
            and words(f"{candidate.title} {candidate.subtitle}") == title
        ),
        best,
    )


def _title_candidate(page: FieldPage) -> TitlePage | None:
    headings = [block for block in page.blocks if block.kind == "heading"]
    publisher = _publisher(page)
    if headings:
        run = _title_run(page, max(headings, key=_size))
    else:
        run = _title_before_credit(page) if publisher is not None else []
    return _title_page(page, run, publisher) if run else None


def _title_page(
    page: FieldPage, run: list[RenderBlock], publisher: tuple[str, RenderBlock] | None
) -> TitlePage:
    title, _, subtitle = " ".join(" ".join(b.text.split()) for b in run).partition(": ")
    used = {block.block_id for block in run}
    if not subtitle:
        subtitle = _subtitle(page, run, used)
    return TitlePage(
        page=page,
        title=title.strip(" :"),
        title_block=run[0],
        subtitle=subtitle.strip(),
        names=_names(page, used),
        publisher=publisher,
    )


def confirmed(title: str, pages: list[FieldPage], title_page: int, headers: list[str]) -> bool:
    """Whether the title's first words recur off the title page."""
    head = " ".join(words(title)[:CONFIRM_WORDS])
    if not head:
        return False
    others = [page.text for page in pages if page.pdf_page != title_page] + headers
    return any(head in " ".join(words(text)) for text in others)


def publisher_line(page: FieldPage) -> tuple[str, RenderBlock] | None:
    """The first line of the page that names a publisher."""
    return _publisher(page)


def publisher_name(line: str) -> str:
    """The sentence of a copyright line that names the publisher, without the mark and years."""
    for sentence in _SENTENCE.split(line):
        if _PUBLISHER.search(sentence):
            return " ".join(_MARK.sub("", sentence).split()).strip(" ,.")
    return line


def _size(block: RenderBlock) -> float:
    if block.region is None:
        return 0.0
    lines = max(1, block.text.count("\n") + 1)
    return (block.region.y1 - block.region.y0) / lines


def _title_run(page: FieldPage, top: RenderBlock) -> list[RenderBlock]:
    blocks = list(page.blocks)
    start = blocks.index(top)
    run = [top]
    for block in blocks[start + 1 :]:
        if block.kind != "heading" or _size(block) < SAME_SIZE * _size(top):
            break
        run.append(block)
    return run


def _title_before_credit(page: FieldPage) -> list[RenderBlock]:
    """An editor credit and imprint can corroborate title typography in untyped OCR."""
    for index, credit in enumerate(page.blocks):
        size = _size(credit)
        if size == 0 or not _standalone_editor_credit(credit.text):
            continue
        first = index
        while first > 0 and _size(page.blocks[first - 1]) >= TITLE_TO_CREDIT_SIZE * size:
            first -= 1
        return list(page.blocks[first:index])
    return []


def _standalone_editor_credit(text: str) -> bool:
    return names_editors(text) and not strip_roles(text)


def _subtitle(page: FieldPage, run: list[RenderBlock], used: set[str]) -> str:
    blocks = list(page.blocks)
    after = blocks.index(run[-1]) + 1
    if after >= len(blocks):
        return ""
    block = blocks[after]
    text = " ".join(block.text.split())
    # Directly under the title, a heading is the subtitle even when it is name-shaped.
    plain = (
        block.kind == "heading"
        and len(text.split()) <= MAX_SUBTITLE_WORDS
        and not _PUBLISHER.search(text)
        and not names_editors(text)
    )
    if plain:
        used.add(block.block_id)
        return text
    return ""


def _names(page: FieldPage, used: set[str]) -> list[tuple[str, bool, RenderBlock]]:
    found: list[tuple[str, bool, RenderBlock]] = []
    blocks = [block for block in page.blocks if block.block_id not in used]
    editor_credit = False
    for index, block in enumerate(blocks):
        editor_credit = editor_credit or any(
            _standalone_editor_credit(line) for line in block.text.splitlines()
        )
        nearby = " ".join(b.text for b in blocks[max(0, index - 1) : index + 2])
        editors = editor_credit or names_editors(nearby)
        found.extend((name, editors, block) for name in _line_names(block.text))
    return found


def _line_names(text: str) -> list[str]:
    """The personal names on the lines of a block that does not name a publisher."""
    found: list[str] = []
    for line in text.splitlines():
        if _PUBLISHER.search(line) or _AFFILIATION.search(line):
            continue
        candidates = split_names(line) if "," in line else [strip_roles(line)]
        found.extend(name for name in candidates if looks_like_name(name))
    return found


def _publisher(page: FieldPage) -> tuple[str, RenderBlock] | None:
    for block in page.blocks:
        for line in block.text.splitlines():
            line = " ".join(line.split())
            if _PUBLISHER.search(line) and len(line.split()) <= MAX_SUBTITLE_WORDS:
                return line, block
    return None
