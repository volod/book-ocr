"""Hand-built page profiles for alignment and ranking tests: no run, no PDF."""

import random
from pathlib import Path

from book_ocr.recovery.multiscan.profile import PageProfile, ScanProfile, printed_number

_WORDS = tuple(f"w{index}" for index in range(400))


def words(seed: str, count: int = 40) -> str:
    rng = random.Random(seed)
    return " ".join(rng.choice(_WORDS) for _ in range(count))


def page(
    pdf_page: int,
    text: str,
    printed: str | None = None,
    *,
    observed: bool = True,
    copy_of: int | None = None,
    uncertain: int = 0,
    failed: bool = False,
    coverage: str = "read",
    defects: tuple[str, ...] = (),
) -> PageProfile:
    scheme = "arabic" if printed is not None else "none"
    return PageProfile(
        pdf_page=pdf_page,
        printed=printed,
        scheme=scheme,
        number=printed_number(printed, scheme),
        observed=observed,
        tokens=tuple(text.split()),
        text=text,
        failed=failed,
        coverage=coverage,
        uncertain=uncertain,
        defects=defects,
        copy_of=copy_of,
    )


def scan(label: str, *pages: PageProfile) -> ScanProfile:
    from book_ocr.contracts.run import BookOcrRunConfig, BookSourceRecord, BookStageSpec

    source = BookSourceRecord(
        original_path=f"/{label}.pdf",
        sha256="0" * 64,
        size_bytes=1,
        page_count=len(pages),
        policy="reference",
        stored_path=f"/{label}.pdf",
    )
    config = BookOcrRunConfig(
        schema_id="book-ocr.run-config",
        schema_version="1.0.0",
        kind="book-ocr-run-config",
        run_id=label,
        created_at="2026-01-01T00:00:00+00:00",
        source=source,
        pages_spec="1-",
        pages=[item.pdf_page for item in pages],
        batch_pages=1,
        max_attempts=1,
        stages=[BookStageSpec(name="render")],
    )
    return ScanProfile(Path(f"/{label}"), label, config, tuple(pages), 0)
