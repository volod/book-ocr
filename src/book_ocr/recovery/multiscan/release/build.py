"""Assemble a self-contained reading edition from a published merge."""

import json
from collections import Counter, defaultdict
from dataclasses import replace
from pathlib import Path
from string import Template
from tempfile import TemporaryDirectory

from book_ocr.contracts.multiscan import MergePlan, ScanComparison
from book_ocr.recovery.identity.record import read_identity
from book_ocr.recovery.multiscan.approval.artifacts import (
    read_approval,
    stale_artifacts,
    validation_path,
)
from book_ocr.recovery.multiscan.approval.summary import render_markdown
from book_ocr.recovery.multiscan.constants import COMPARISON_JSON, PACKAGE_FILENAME
from book_ocr.recovery.multiscan.plan import plan_path, read_plan
from book_ocr.recovery.multiscan.release.archive import publish
from book_ocr.recovery.multiscan.release.reader import reader
from book_ocr.recovery.multiscan.release.reading import reading_text, searchable
from book_ocr.recovery.multiscan.results import resolve_run
from book_ocr.recovery.pipeline.config import read_config
from book_ocr.recovery.pipeline.source import verify_source
from book_ocr.recovery.publication.vault.load import load_book
from book_ocr.recovery.publication.vault.types import BookLoad, RenderBlock
from book_ocr.recovery.resolve.io import decisions_path
from book_ocr.recovery.review.agent import require_applied
from book_ocr.recovery.review.files import reviewer_edits
from book_ocr.support.fsutil import sha256_file

type Files = dict[str, Path | bytes]


def _originals(plan: MergePlan, comparison: ScanComparison, files: Files) -> str:
    selected = Counter(p.scan for p in plan.pages)
    rows = []
    for inp, stats in zip(plan.inputs, comparison.scans, strict=True):
        directory = Path(inp.run_dir)
        source = read_config(directory).source
        if (stats.scan, stats.source_sha256, stats.pdf_pages) != (
            inp.scan,
            inp.source_sha256,
            source.page_count,
        ) or source.sha256 != inp.source_sha256:
            raise ValueError("Source scan differs from merge plan")
        pdf = verify_source(directory, source)
        name = f"Originals/Scan-{inp.scan + 1}.pdf"
        files[name] = pdf
        rows.append(
            f"| [Scan {inp.scan + 1}]({name}) | {stats.pdf_pages:,} | {pdf.stat().st_size / 2**20:.1f} | {stats.duplicates} | {stats.failed_pages} | {stats.turned_pages} | {selected[inp.scan]:,} |"
        )
    return "\n".join(rows)


def _vault(run: Path, digest: str, files: Files) -> str:
    validation = validation_path(run)
    if validation is None:
        raise ValueError("The run has no validated vault; render and validate it first")
    record = json.loads(validation.read_bytes())
    vault = validation.parent.parent
    if not record["ok"] or record["source"]["sha256"] != digest:
        raise ValueError("Vault validation failed or belongs to another PDF")
    _vault_files(vault, digest, files)
    render = json.loads((vault / "metadata/render.json").read_bytes())
    render.pop("run_dir", None)
    render["source_policy"] = "copy"
    files["Vault/metadata/render.json"] = json.dumps(render, indent=2).encode()
    required = [
        "00_Table_of_Contents.md",
        "05_Pages.md",
        "source/merged.pdf",
        *render["content_files"],
    ]
    if (
        any(f"Vault/{name}" not in files for name in required)
        or sha256_file(vault / "source/merged.pdf") != digest
    ):
        raise ValueError("Incomplete vault or mismatched PDF")
    return "\n".join(f"- {warning}" for warning in record["warnings"]) or "No warnings."


def _evidence(run: Path, files: Files) -> str:
    if decisions_path(run).exists():
        files["Evidence/decisions.json"] = decisions_path(run)
    approval = read_approval(run)
    if approval is None:
        return "No approval recorded."
    if changed := stale_artifacts(run, approval):
        raise ValueError(f"Stale approval: {', '.join(changed)}")
    files["Evidence/approval.md"] = render_markdown(approval).encode()
    return f"[{approval.verdict}](Evidence/approval.md) across {len(approval.checks)} checks and {len(approval.sample)} sampled pages."


def build_release(result: Path, output: Path) -> Path:
    """Validate before publishing. Keep the output outside the source run."""
    from book_ocr.knowledge_package.verify import verify_package

    run = resolve_run(result)
    plan = read_plan(plan_path(result))
    comparison = ScanComparison.model_validate_json((result / COMPARISON_JSON).read_bytes())
    digest = plan.merged_sha256
    package = result / PACKAGE_FILENAME
    if output.resolve().is_relative_to(run.resolve()) or output.resolve() == package.resolve():
        raise ValueError("Choose a release path outside the run and knowledge package")
    if read_config(run).source.sha256 != digest or verify_package(package).source.sha256 != digest:
        raise ValueError("Merge, run and knowledge package must share the same source")
    files: Files = {"Data/knowledge.zip": package}
    identity = read_identity(run)
    stats: dict[str, str | int] = dict(
        approval=_evidence(run, files),
        warnings=_vault(run, digest, files),
        sources=_originals(plan, comparison, files),
        pages=len(plan.pages),
        inputs=len(plan.inputs),
        gaps=len(plan.missing_everywhere),
        notes=sum(name.startswith("Vault/content/") and name.endswith(".md") for name in files),
        citation=identity.citation if identity else plan.inputs[0].citation,
    )
    require_applied(run)
    book = _labels(load_book(run), plan)
    blocks: dict[int, list[RenderBlock]] = defaultdict(list)
    for block in book.blocks:
        blocks[block.pdf_page].append(block)
    edits = Counter(int(edit.page_id.removeprefix("p")) for edit in reviewer_edits(run))
    stats.update(
        edits=sum(edits.values()),
        edited=len(edits),
        failed=len({b.pdf_page for b in book.blocks if b.failed}),
    )
    stats["differences"] = reader(plan, comparison, book, blocks, edits, files)
    files["Book/Text.txt"] = reading_text(book, blocks)
    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=output.parent) as tmp:
        pdf = Path(tmp) / "Searchable.pdf"
        stats["searchable"] = searchable(book, blocks, run, pdf)
        files["Book/Searchable.pdf"] = pdf
        template = Template(Path(__file__).with_name("README.md.in").read_text(encoding="utf-8"))
        files["README.md"] = template.substitute(stats).encode()
        publish(files, output)
    return output


def _vault_files(vault: Path, digest: str, files: Files) -> None:
    for path in sorted(vault.rglob("*")):
        rel = path.relative_to(vault)
        if any(part.startswith(".") for part in rel.parts):
            continue
        if path.is_symlink() and not (rel.parent == Path("source") and sha256_file(path) == digest):
            raise ValueError(f"Unexpected link in vault: {rel}")
        if path.is_file():
            files[f"Vault/{rel.as_posix()}"] = path


def _labels(book: BookLoad, plan: MergePlan) -> BookLoad:
    """Use the same slot labels in PDF, text, CSV and reader, without changing the vault."""
    pages = []
    for row, slot in zip(book.structure.pages, plan.pages, strict=True):
        if row.pdf_page != slot.merged_page:
            raise ValueError("Inconsistent merge order")
        pages.append(row.model_copy(update={"printed": slot.printed}))
    return replace(book, structure=book.structure.model_copy(update={"pages": pages}))
