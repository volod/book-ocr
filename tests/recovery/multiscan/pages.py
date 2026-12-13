"""Hand-built page profiles for alignment and ranking tests: no run, no PDF."""

import hashlib
import random
from pathlib import Path

from book_ocr.recovery.identity.match import Identity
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


def unidentified(profile: ScanProfile) -> Identity:
    """An identity with no bibliographic field and no text key: the citation names the scan."""
    from book_ocr.contracts.identity import Bibliographic, DocumentIdentity, IdentityScan, TextKey

    sha = hashlib.sha256(profile.label.encode("utf-8")).hexdigest()
    record = DocumentIdentity(
        run_id=profile.label,
        source_sha256=sha,
        citation=f"Unidentified text [scan {sha[:8]}].",
        level="scan",
        folder_name=f"{profile.label}-{sha[:8]}",
        bibliographic=Bibliographic(language="und"),
        text_key=TextKey(shingle_words=5, sample_rate=64, words=0, anchors=0),
        scan=IdentityScan(
            source_sha256=sha, checksum=sha[:8], merged=False, pdf_pages=1, repeated_pages=0
        ),
    )
    return Identity(profile.run_dir, record, frozenset())
