"""The checks an approval computes from the result before anyone looks at a page."""

import json
from pathlib import Path

from book_ocr.contracts.multiscan import CheckStatus
from book_ocr.recovery.multiscan.approval.artifacts import merge_plan_of, validation_path
from book_ocr.recovery.multiscan.profile import PageProfile, ScanProfile
from book_ocr.recovery.multiscan.ranges import missing_arabic
from book_ocr.recovery.multiscan.results import package_of
from book_ocr.recovery.review.io import queue_path

# Scan defects that lose or misplace content on the page they mark.
_LOSSY = ("duplicate", "dark", "partial", "out-of-order", "repeated-folio")
Check = tuple[str, str, CheckStatus, str]


def compute_checks(profile: ScanProfile) -> list[Check]:
    """(check id, title, status, detail) for each check, in the order the operator meets them."""
    run_dir = profile.run_dir
    return [
        _failed(profile.pages),
        _queue(run_dir, profile.open_review_items),
        _vault(run_dir),
        _defects(profile.pages),
        _gaps(profile.pages),
        _package(run_dir),
        *_merge(run_dir),
    ]


def _failed(pages: tuple[PageProfile, ...]) -> Check:
    failed = [str(page.pdf_page) for page in pages if page.failed]
    if not failed:
        return ("pages-recovered", "Every page recovered", "pass", f"{len(pages)} pages read")
    return (
        "pages-recovered",
        "Every page recovered",
        "fail",
        f"failed PDF pages {', '.join(failed)}",
    )


def _queue(run_dir: Path, open_items: int) -> Check:
    title = "Review queue resolved"
    if not queue_path(run_dir).is_file():
        return ("review-queue", title, "fail", "no review queue; run book-ocr review-queue build")
    if open_items:
        return ("review-queue", title, "warn", f"{open_items} review entries still open")
    return ("review-queue", title, "pass", "no open review entries")


def _vault(run_dir: Path) -> Check:
    title = "Vault validated"
    path = validation_path(run_dir)
    if not path.is_file():
        return ("vault", title, "warn", "no validated vault under the run")
    report = json.loads(path.read_text(encoding="utf-8"))
    if report.get("ok") is True:
        return ("vault", title, "pass", "book-ocr validate passed")
    return ("vault", title, "fail", f"{len(report.get('checks', []))} validation findings")


def _defects(pages: tuple[PageProfile, ...]) -> Check:
    counts = {kind: sum(kind in page.defects for page in pages) for kind in _LOSSY}
    found = {kind: count for kind, count in counts.items() if count}
    title = "No scan defect loses content"
    if not found:
        return ("scan-defects", title, "pass", "no duplicate, dark, partial, or misplaced page")
    detail = ", ".join(f"{count} {kind}" for kind, count in found.items())
    return ("scan-defects", title, "warn", detail)


def _gaps(pages: tuple[PageProfile, ...]) -> Check:
    values = sorted({page.number[1] for page in pages if page.number and page.number[0] == 2})
    title = "No printed page missing"
    if not values:
        return ("printed-gaps", title, "warn", "no arabic printed page numbers were read")
    missing = missing_arabic(values)
    if not missing:
        return ("printed-gaps", title, "pass", f"printed pages {values[0]}-{values[-1]} all held")
    return ("printed-gaps", title, "warn", f"missing printed {', '.join(missing)}")


def _package(run_dir: Path) -> Check:
    from book_ocr.knowledge_package.verify import verify_package

    title = "Knowledge package verifies"
    package = package_of(run_dir)
    if package is None:
        return ("package", title, "warn", "no knowledge package beside the run")
    try:
        verify_package(package)
    except (OSError, ValueError) as exc:
        return ("package", title, "fail", f"{package.name}: {exc}")
    return ("package", title, "pass", f"{package.name} verified")


def _merge(run_dir: Path) -> list[Check]:
    from book_ocr.recovery.multiscan.merge import read_plan

    path = merge_plan_of(run_dir)
    if path is None:
        return []
    plan = read_plan(path)
    decided = sum(not page.reason.startswith(("tie", "only")) for page in plan.pages)
    detail = (
        f"merged from {len(plan.inputs)} scans; {decided} pages chosen by quality; "
        f"recognition reused {plan.reused_stages}, recomputed {plan.recomputed_stages}"
    )
    return [("merge", "Merge provenance recorded", "pass", detail)]
