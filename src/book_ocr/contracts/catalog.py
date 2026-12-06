"""Every record family a recovery run writes, its current version, and its JSON Schema export.

Each family has one version and no legacy read form: a resume refuses any other. `read_current`
dispatches a decoded record on its own `schema_id` and validates it with the current model, so a
caller that does not know which family a file holds still gets a typed record or a named refusal.
`schema_exports` renders the committed `schemas/<schema_id>/<version>.schema.json` files;
`python -m book_ocr.contracts.catalog --check` fails when they drift from the models.
"""

import argparse
import hashlib
import json
import logging
import sys
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path

from pydantic import BaseModel

from book_ocr.contracts.blocks import PageBlockLedger
from book_ocr.contracts.classes import PageClassRecord, PilotSelection
from book_ocr.contracts.corpus_graph import CORPUS_GRAPH_SCHEMA_ID, CorpusKnowledgeGraph
from book_ocr.contracts.graph import GRAPH_SCHEMA_ID, GRAPH_SCHEMA_VERSION, BookKnowledgeGraph
from book_ocr.contracts.ontology import ONTOLOGY_SCHEMA_ID, ONTOLOGY_SCHEMA_VERSION, BookOntology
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
from book_ocr.contracts.projection import CITATIONS_SCHEMA_ID, PdfCitations
from book_ocr.contracts.references import (
    REFERENCES_SCHEMA_ID,
    REFERENCES_SCHEMA_VERSION,
    BookReferences,
)
from book_ocr.contracts.resolve import (
    ModelCorrections,
    PageCorrectionOverlay,
    PageResolvedText,
    ReviewerDecisions,
)
from book_ocr.contracts.review import (
    MANIFEST_SCHEMA_ID,
    QUEUE_SCHEMA_ID,
    QualityManifest,
    ReviewQueue,
)
from book_ocr.contracts.run import BookOcrRunConfig, BookPageManifest, BookStageRecord
from book_ocr.contracts.scan_condition import SCAN_CONDITION_SCHEMA_ID, ScanCondition
from book_ocr.contracts.structure import STRUCTURE_SCHEMA_ID, DocumentStructure
from book_ocr.contracts.taxonomy import TAXONOMY_SCHEMA_ID, BookTaxonomyMappings
from book_ocr.contracts.term_candidates import TERM_CANDIDATES_SCHEMA_ID, BookTermCandidates
from book_ocr.support.project_root import discover_project_root

_LOG = logging.getLogger(__name__)

CURRENT_VERSION = "1.0.0"
SCHEMA_DIALECT = "https://json-schema.org/draft/2020-12/schema"
SCHEMA_DIRNAME = "schemas"


class ContractError(ValueError):
    """A record names no known family, or a version this build does not read."""


@dataclass(frozen=True)
class ContractFamily:
    """One registered family: its identity, its current model, and what it holds."""

    schema_id: str
    description: str
    model: type[BaseModel]
    version: str = CURRENT_VERSION


FAMILIES: tuple[ContractFamily, ...] = (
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
        CORPUS_GRAPH_SCHEMA_ID,
        "Shared reference and reviewer groups with evidence from recovered books.",
        CorpusKnowledgeGraph,
    ),
    ContractFamily(
        STRUCTURE_SCHEMA_ID,
        "Printed pages, hierarchy, and figure, table, and equation numbers of one scanned book.",
        DocumentStructure,
    ),
    ContractFamily(
        GRAPH_SCHEMA_ID,
        "Evidenced nodes and edges for one book.",
        BookKnowledgeGraph,
        GRAPH_SCHEMA_VERSION,
    ),
    ContractFamily(
        "book-ocr.model-corrections",
        "Model edits for one scanned page, read by resolution and not produced by it.",
        ModelCorrections,
    ),
    ContractFamily(
        ONTOLOGY_SCHEMA_ID,
        "Source-grounded concepts, aliases, relationships, and review proposals of one book.",
        BookOntology,
        ONTOLOGY_SCHEMA_VERSION,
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
        TAXONOMY_SCHEMA_ID,
        "Evidence-scoped SKOS mapping proposals and reviewer verdicts for one book.",
        BookTaxonomyMappings,
    ),
    ContractFamily(
        TERM_CANDIDATES_SCHEMA_ID,
        "Typed term and entity proposals with resolved-text evidence from one book.",
        BookTermCandidates,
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
    ),
    ContractFamily(
        SCAN_CONDITION_SCHEMA_ID,
        "Pages a projected scan holds twice, lacks, or misorders, and pages in poor condition.",
        ScanCondition,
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


def schema_relative_path(found: ContractFamily) -> str:
    return f"{found.schema_id}/{found.version}.schema.json"


def json_schema(found: ContractFamily) -> dict[str, object]:
    """The validation JSON Schema of one family, with its dialect and stable id."""
    schema = found.model.model_json_schema(mode="validation")
    schema["$schema"] = SCHEMA_DIALECT
    schema["$id"] = schema_urn(found.schema_id, found.version)
    return schema


def schema_urn(schema_id: str, version: str) -> str:
    """The schema's stable id in the namespace of the id's first segment.

    Every family this library owns is `urn:book-ocr:...`; the shared page-citation record keeps
    the `llb` namespace it was defined in, as its schema id does.
    """
    namespace = schema_id.split(".", 1)[0]
    return f"urn:{namespace}:artifact-contract:{schema_id}:{version}"


def schema_digest(schema_id: str) -> str:
    """The SHA-256 of the published JSON Schema of the family ``schema_id``."""
    found = family(schema_id)
    return hashlib.sha256(_json_bytes(json_schema(found))).hexdigest()


def schema_exports() -> dict[str, bytes]:
    """Every committed schema file, keyed by its path under `schemas/`."""
    return {
        schema_relative_path(found): _json_bytes(json_schema(found))
        for found in sorted(FAMILIES, key=lambda item: item.schema_id)
    }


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
    problems.extend(
        f"unregistered schema: {path}"
        for path in sorted(actual - {root / relative for relative in expected})
    )
    return problems


def write_exports(root: Path) -> None:
    for relative, content in schema_exports().items():
        path = root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)


def _json_bytes(value: object) -> bytes:
    return (json.dumps(value, indent=2, sort_keys=True, ensure_ascii=True) + "\n").encode("ascii")


def main(argv: Sequence[str] | None = None) -> int:
    """Check, or with ``--write`` refresh, the committed schema exports."""
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    parser = argparse.ArgumentParser(prog="python -m book_ocr.contracts.catalog")
    parser.add_argument("--root", type=Path, default=None, help="project root")
    parser.add_argument("--write", action="store_true", help="rewrite the schema files")
    args = parser.parse_args(argv)
    root = discover_project_root(args.root) / SCHEMA_DIRNAME
    if args.write:
        write_exports(root)
    problems = export_problems(root)
    for problem in problems:
        _LOG.error("[contracts] %s", problem)
    _LOG.info("[contracts] %d family(ies), %d finding(s)", len(FAMILIES), len(problems))
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
