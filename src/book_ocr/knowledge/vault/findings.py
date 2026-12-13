"""The ontology profile check of a book vault, as recovery's validator reports it."""

from pathlib import Path

from kn_ontology.vault.validate.profiles import ontology_findings as profile_findings
from kn_ontology.vault.validate.types import RenderedVault

from book_ocr.knowledge.vault.conventions import BOOK_VAULT
from book_ocr.recovery.publication.validate.types import BookContext, Finding
from book_ocr.recovery.publication.vault.constants import RENDER_MANIFEST_FILENAME

_MANIFEST = f"metadata/{RENDER_MANIFEST_FILENAME}"


def ontology_findings(ctx: BookContext, anchors: dict[Path, set[str]]) -> list[Finding]:
    vault = RenderedVault(
        root=ctx.book_dir,
        profile=ctx.ontology_profile,
        manifest=_MANIFEST,
        source_sha256=ctx.config.source.sha256,
        book=ctx.render_book,
        docs=ctx.docs,
        citation=ctx.identity.citation if ctx.identity is not None else None,
    )
    return [
        Finding(row.check, row.file, row.detail)
        for row in profile_findings(vault, anchors, BOOK_VAULT)
    ]
