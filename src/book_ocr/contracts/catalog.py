"""Every record family a recovery run writes, its current version, and its JSON Schema export.

Each family has one version and no legacy read form: a resume refuses any other. `read_current`
dispatches a decoded record on its own `schema_id` and validates it with the current model, so a
caller that does not know which family a file holds still gets a typed record or a named refusal.
`schema_exports` renders the committed `schemas/<schema_id>/<version>.schema.json` files;
`python -m book_ocr.contracts.catalog` fails when they drift from the models, or when the committed
key registry manifest drifts from `contracts.keys`.
"""

import argparse
import hashlib
import logging
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path

from kn_ontology.contracts.catalog import (
    FAMILIES as ONTOLOGY_FAMILIES,
)
from kn_ontology.contracts.catalog import (
    ContractFamily,
    json_bytes,
    json_schema,
)
from kn_ontology.contracts.catalog import (
    schema_exports as render_schema_exports,
)
from kn_ontology.contracts.catalog import schema_relative_path as schema_relative_path
from kn_ontology.contracts.catalog import schema_urn as schema_urn
from pydantic import BaseModel

from book_ocr.contracts.blocks import PageBlockLedger
from book_ocr.contracts.classes import PageClassRecord, PilotSelection
from book_ocr.contracts.identity import (
    ANCHORS_SCHEMA_ID,
    DECLARATIONS_SCHEMA_ID,
    IDENTITY_SCHEMA_ID,
    ContentAnchors,
    DocumentIdentity,
    IdentityDeclarations,
)
from book_ocr.contracts.identity_proposal import PROPOSAL_SCHEMA_ID, IdentityProposal
from book_ocr.contracts.multiscan import (
    COMPARISON_SCHEMA_ID,
    MERGE_PLAN_SCHEMA_ID,
    MergePlan,
    ScanComparison,
)
from book_ocr.contracts.package import (
    PACKAGE_SCHEMA_ID,
    PACKAGE_SCHEMA_VERSION,
    SUMMARY_SCHEMA_ID,
    BookReviewSummary,
    KnowledgePackageManifest,
)
from book_ocr.contracts.pilot_review import (
    PILOT_ACCEPTANCE_VERSION,
    PILOT_AGENT_CHECK,
    PILOT_AGENT_CHECK_VERSION,
    PILOT_PAGE_REVISION,
    PILOT_REFERENCE_ACCEPTANCE,
    PILOT_REVIEW_MANIFEST,
    PilotAgentCheck,
    PilotPageRevision,
    PilotReferenceAcceptance,
    PilotReviewManifest,
)
from book_ocr.contracts.preprocess import PageSignals, VariantManifest
from book_ocr.contracts.projection import (
    CITATIONS_SCHEMA_ID,
    CITATIONS_SCHEMA_VERSION,
    PdfCitations,
)
from book_ocr.contracts.publication import HISTORY_SCHEMA_ID, PublicationHistory
from book_ocr.contracts.references import (
    REFERENCES_SCHEMA_ID,
    REFERENCES_SCHEMA_VERSION,
    BookReferences,
)
from book_ocr.contracts.registry_file import registry_problems, write_registry
from book_ocr.contracts.resolve import (
    ModelCorrections,
    PageCorrectionOverlay,
    PageResolvedText,
    ReviewerDecisions,
)
from book_ocr.contracts.review import (
    MANIFEST_SCHEMA_ID,
    QUEUE_SCHEMA_ID,
    QUEUE_SCHEMA_VERSION,
    QualityManifest,
    ReviewQueue,
)
from book_ocr.contracts.run import BookOcrRunConfig, BookPageManifest, BookStageRecord
from book_ocr.contracts.scan_approval import (
    AGENT_VERDICTS_SCHEMA_ID,
    APPROVAL_SCHEMA_ID,
    ApprovalVerdicts,
    ScanApproval,
)
from book_ocr.contracts.scan_condition import (
    SCAN_CONDITION_SCHEMA_ID,
    SCAN_CONDITION_SCHEMA_VERSION,
    ScanCondition,
)
from book_ocr.contracts.segmentation import SEGMENTATION_SCHEMA_ID, Segmentation
from book_ocr.contracts.structure import STRUCTURE_SCHEMA_ID, DocumentStructure
from book_ocr.support.project_root import discover_project_root

_LOG = logging.getLogger(__name__)

SCHEMA_DIRNAME = "schemas"


class ContractError(ValueError):
    """A record names no known family, or a version this build does not read."""


FAMILIES: tuple[ContractFamily, ...] = (
    *ONTOLOGY_FAMILIES,
    ContractFamily(
        "book-ocr.block-ledger",
        "One scanned page's blocks, raw engine readings, and uncertainty spans.",
        PageBlockLedger,
    ),
    ContractFamily(
        "book-ocr.correction-overlay",
        "Edits applied to one scanned page, and edits a rebuilt ledger orphaned.",
        PageCorrectionOverlay,
    ),
    ContractFamily(
        STRUCTURE_SCHEMA_ID,
        "Printed pages, hierarchy, and figure, table, and equation numbers of one scanned book.",
        DocumentStructure,
    ),
    ContractFamily(
        "book-ocr.model-corrections",
        "Model edits for one scanned page, read by resolution and not produced by it.",
        ModelCorrections,
    ),
    ContractFamily(
        "book-ocr.page-classes",
        "Every class one scanned page matches, and the class an engine stage routes on.",
        PageClassRecord,
    ),
    ContractFamily(
        "book-ocr.page-manifest",
        "Per-page, per-stage ledger of one scanned-book recovery run.",
        BookPageManifest,
    ),
    ContractFamily(
        "book-ocr.page-signals",
        "One scanned page's measured signal vector.",
        PageSignals,
    ),
    ContractFamily(
        PILOT_REFERENCE_ACCEPTANCE,
        "Checksums and reviewer acceptances for a finalized pilot reference.",
        PilotReferenceAcceptance,
        PILOT_ACCEPTANCE_VERSION,
    ),
    ContractFamily(
        PILOT_AGENT_CHECK,
        "The agent's check of one pilot pre-draft page against its scan, field by field.",
        PilotAgentCheck,
        PILOT_AGENT_CHECK_VERSION,
    ),
    ContractFamily(
        PILOT_REVIEW_MANIFEST,
        "Frozen scan, pre-draft digest, and blind reading notes for a book pilot.",
        PilotReviewManifest,
    ),
    ContractFamily(
        PILOT_PAGE_REVISION,
        "One saved pilot page edit and its human acceptance decision.",
        PilotPageRevision,
    ),
    ContractFamily(
        "book-ocr.pilot-selection",
        "The seeded pilot pages, the class each one represents, and the signals that placed it.",
        PilotSelection,
    ),
    ContractFamily(
        MANIFEST_SCHEMA_ID,
        "One row per uncertain span of a scanned book, grouped by PDF page.",
        QualityManifest,
    ),
    ContractFamily(
        "book-ocr.resolved-page",
        "One scanned page's resolved text, with the provenance of every span.",
        PageResolvedText,
    ),
    ContractFamily(
        QUEUE_SCHEMA_ID,
        "Uncertain spans and reference mapping proposals opened by a review workbench.",
        ReviewQueue,
        QUEUE_SCHEMA_VERSION,
    ),
    ContractFamily(
        "book-ocr.reviewer-decisions",
        "Reviewer edits for a scanned-book run, kept outside the stage cache.",
        ReviewerDecisions,
    ),
    ContractFamily(
        "book-ocr.run-config",
        "What one scanned-book recovery run is: source, pages, stages, models.",
        BookOcrRunConfig,
    ),
    ContractFamily(
        "book-ocr.stage-record",
        "One stage's outcome on one page and the cache key it was produced under.",
        BookStageRecord,
    ),
    ContractFamily(
        "book-ocr.variant-manifest",
        "The image variants generated for one scanned page, and the maps back.",
        VariantManifest,
    ),
    ContractFamily(
        REFERENCES_SCHEMA_ID,
        "Printed citations, index lines, and hierarchy place of one projected document.",
        BookReferences,
        REFERENCES_SCHEMA_VERSION,
    ),
    ContractFamily(
        CITATIONS_SCHEMA_ID,
        "The PDF page every character range of one projected document came from.",
        PdfCitations,
        CITATIONS_SCHEMA_VERSION,
    ),
    ContractFamily(
        SEGMENTATION_SCHEMA_ID,
        "The source blocks and split boundaries of every content part of one scan.",
        Segmentation,
    ),
    ContractFamily(
        HISTORY_SCHEMA_ID,
        "Every publication of one scan's document parts in one named history, in order.",
        PublicationHistory,
    ),
    ContractFamily(
        SCAN_CONDITION_SCHEMA_ID,
        "Pages a projected scan holds twice, lacks, or misorders, and pages in poor condition.",
        ScanCondition,
        SCAN_CONDITION_SCHEMA_VERSION,
    ),
    ContractFamily(
        IDENTITY_SCHEMA_ID,
        "The citation of one recovered result and the evidence of every field behind it.",
        DocumentIdentity,
    ),
    ContractFamily(
        ANCHORS_SCHEMA_ID,
        "Every content anchor of one recovered result, for comparing results by their text.",
        ContentAnchors,
    ),
    ContractFamily(
        DECLARATIONS_SCHEMA_ID,
        "Bibliographic values a person declared or adopted for one result, and cleared fields.",
        IdentityDeclarations,
    ),
    ContractFamily(
        PROPOSAL_SCHEMA_ID,
        "An agent's reading of the bibliographic fields from the candidate pages of one result.",
        IdentityProposal,
    ),
    ContractFamily(
        COMPARISON_SCHEMA_ID,
        "Pages of two or more scans of one edition aligned, ranked, and related, with a choice.",
        ScanComparison,
    ),
    ContractFamily(
        MERGE_PLAN_SCHEMA_ID,
        "The source page of every page of a merged scan, its inputs' citations, and its run.",
        MergePlan,
    ),
    ContractFamily(
        APPROVAL_SCHEMA_ID,
        "An operator's verdict on one recovered result, bound to the artifacts it judged.",
        ScanApproval,
    ),
    ContractFamily(
        AGENT_VERDICTS_SCHEMA_ID,
        "An agent's or second-opinion model's verdicts on an approval's sampled pages.",
        ApprovalVerdicts,
    ),
    ContractFamily(
        PACKAGE_SCHEMA_ID,
        "The identity, provenance, rights, and member digests of one knowledge package.",
        KnowledgePackageManifest,
        PACKAGE_SCHEMA_VERSION,
    ),
    ContractFamily(
        SUMMARY_SCHEMA_ID,
        "Queued spans and open markers per page of one knowledge package.",
        BookReviewSummary,
    ),
)

_BY_ID = {family.schema_id: family for family in FAMILIES}


def family(schema_id: str) -> ContractFamily:
    """The registered family named ``schema_id``."""
    try:
        return _BY_ID[schema_id]
    except KeyError:
        known = ", ".join(sorted(_BY_ID))
        raise ContractError(f"unknown schema_id {schema_id!r}; registered: [{known}]") from None


def read_current(record: Mapping[str, object], *, source: str = "<record>") -> BaseModel:
    """Validate a decoded record as the current version of the family it names."""
    schema_id = record.get("schema_id")
    version = record.get("schema_version")
    if not isinstance(schema_id, str) or not isinstance(version, str):
        raise ContractError(f"{source}: the record carries no schema_id and schema_version")
    found = family(schema_id)
    if version != found.version:
        raise ContractError(
            f"{source}: {schema_id} version {version!r} is not read; current is {found.version}"
        )
    return found.model.model_validate(dict(record))


def schema_digest(schema_id: str) -> str:
    """The SHA-256 of the published JSON Schema of the family ``schema_id``."""
    found = family(schema_id)
    return hashlib.sha256(json_bytes(json_schema(found))).hexdigest()


def schema_exports() -> dict[str, bytes]:
    """Every committed schema file, keyed by its path under `schemas/`."""
    return render_schema_exports(FAMILIES)


def export_problems(root: Path) -> list[str]:
    """Missing, drifted, or unregistered schema files under ``root``."""
    expected = schema_exports()
    problems = [
        f"missing generated schema: {root / relative}"
        for relative in expected
        if not (root / relative).is_file()
    ]
    problems.extend(
        f"generated schema drift: {root / relative}"
        for relative, content in expected.items()
        if (root / relative).is_file() and (root / relative).read_bytes() != content
    )
    actual = {path for path in root.rglob("*.schema.json")} if root.is_dir() else set()
    unregistered = sorted(actual - {root / relative for relative in expected})
    problems.extend(f"unregistered schema: {path}" for path in unregistered)
    return problems


def write_exports(root: Path) -> None:
    for relative, content in schema_exports().items():
        path = root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)


def main(argv: Sequence[str] | None = None) -> int:
    """Check, or with ``--write`` refresh, the committed schemas and key registry manifest."""
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    parser = argparse.ArgumentParser(prog="python -m book_ocr.contracts.catalog")
    parser.add_argument("--root", type=Path, default=None, help="project root")
    parser.add_argument("--write", action="store_true", help="rewrite the committed files")
    args = parser.parse_args(argv)
    project = discover_project_root(args.root)
    root = project / SCHEMA_DIRNAME
    if args.write:
        write_exports(root)
        write_registry(project)
    problems = export_problems(root) + registry_problems(project)
    for problem in problems:
        _LOG.error("[contracts] %s", problem)
    _LOG.info("[contracts] %d family(ies), %d finding(s)", len(FAMILIES), len(problems))
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
