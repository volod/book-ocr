"""The short Markdown report a comparison writes beside its JSON record, and both files."""

from pathlib import Path

from book_ocr.contracts.multiscan import ScanComparison, ScanRelation, ScanSummary
from book_ocr.recovery.multiscan.constants import COMPARISON_JSON, COMPARISON_MARKDOWN
from book_ocr.support.fsutil import atomic_write_text

# Decided slots listed by name; the rest are counted.
_LISTED_DECISIONS = 25
_ROWS: tuple[tuple[str, str], ...] = (
    ("PDF pages", "pdf_pages"),
    ("Edition pages held", "slots_held"),
    ("... also held by another scan", "shared_slots"),
    ("Pages held twice", "duplicates"),
    ("Failed pages", "failed_pages"),
    ("Blank pages", "blank_pages"),
    ("Dark pages", "dark_pages"),
    ("Partial pages", "partial_pages"),
    ("Turned pages", "turned_pages"),
    ("Content words", "content_words"),
    ("Uncertain spans", "uncertain_spans"),
    ("Uncertain spans per 1000 words", "uncertain_per_1000_words"),
    ("Open review items", "open_review_items"),
    ("Unnumbered pages lacked", "lacks_unnumbered"),
    ("Pages only this scan holds", "unique_slots"),
    ("... with content", "unique_content_slots"),
    ("Pages won", "wins"),
    ("Pages tied for best", "ties"),
)


def write_comparison(record: ScanComparison, out_dir: Path) -> tuple[Path, Path]:
    """Write `scan-comparison.json` and `scan-comparison.md` under `out_dir`."""
    out_dir.mkdir(parents=True, exist_ok=True)
    payload = out_dir / COMPARISON_JSON
    markdown = out_dir / COMPARISON_MARKDOWN
    atomic_write_text(payload, record.model_dump_json(indent=2) + "\n")
    atomic_write_text(markdown, render_markdown(record))
    return payload, markdown


def render_markdown(record: ScanComparison) -> str:
    scans = record.scans
    lines = ["# Scan comparison", "", f"**Recommendation:** {record.recommendation.summary}", ""]
    lines += ["## Scans", ""]
    lines += [f"- `{scan.label}`: {scan.run_dir}" for scan in scans]
    lines += ["", "## Identity", ""]
    lines += [f"- `{scan.label}`: {scan.citation} (level {scan.identity_level})" for scan in scans]
    lines += ["", "| Scans | Relation | Why | Shared text-key tokens | Anchor Jaccard |"]
    lines.append("| --- | --- | --- | --- | --- |")
    lines += [_relation_row(record, row) for row in record.relations]
    lines += ["", "| Reading | " + " | ".join(f"`{scan.label}`" for scan in scans) + " |"]
    lines.append("| --- |" + " --- |" * len(scans))
    for title, name in _ROWS:
        values = " | ".join(str(getattr(scan, name)) for scan in scans)
        lines.append(f"| {title} | {values} |")
    lines.append("| Printed pages lacked | " + " | ".join(_lacks(scan) for scan in scans) + " |")
    lines += ["", "## Edition", ""]
    lines.append(f"- Edition pages found across all scans: {len(record.slots)}")
    missing = ", ".join(record.missing_everywhere) or "none"
    lines.append(f"- Printed pages no scan holds: {missing}")
    lines.append(f"- Printed numbers whose pages disagree: {len(record.conflicts)}")
    for conflict in record.conflicts:
        lines.append(
            f"  - printed {conflict.printed}: `{scans[conflict.scan].label}` PDF "
            f"{conflict.pdf_page} vs `{scans[conflict.other_scan].label}` PDF "
            f"{conflict.other_pdf_page} (text similarity {conflict.similarity:.2f})"
        )
    lines += ["", "## Pages decided by quality", ""]
    lines += _decisions(record)
    lines += ["", _ranking_note(), ""]
    return "\n".join(lines)


def _relation_row(record: ScanComparison, row: ScanRelation) -> str:
    pair = f"`{record.scans[row.scan].label}` / `{record.scans[row.other_scan].label}`"
    jaccard = "-" if row.jaccard is None else f"{row.jaccard:.2f}"
    return f"| {pair} | {row.relation} | {row.reason} | {row.shared_tokens} | {jaccard} |"


def _lacks(scan: ScanSummary) -> str:
    return ", ".join(scan.lacks) or "none"


def _decisions(record: ScanComparison) -> list[str]:
    decided = [slot for slot in record.slots if slot.decided]
    if not decided:
        return ["No page reads better in one scan than in another."]
    lines = []
    for slot in decided[:_LISTED_DECISIONS]:
        winner = slot.candidates[slot.winner]
        name = f"printed {slot.printed}" if slot.printed else f"unnumbered ({slot.slot_id})"
        label = record.scans[winner.scan].label
        lines.append(f"- {name}: `{label}` PDF {winner.pdf_page}, {slot.reason}")
    if len(decided) > _LISTED_DECISIONS:
        lines.append(f"- ... and {len(decided) - _LISTED_DECISIONS} more in the JSON record")
    return lines


def _ranking_note() -> str:
    return (
        "A page wins on the first reading where it is better, in this order: recovered, "
        "not dark or partial, has content words, no unread region, fewer uncertain spans, more "
        "content words. Equal pages tie and go to the scan with fewer uncertain spans per word."
    )
