"""The corpus landing page and one note per cross-book hub."""

from collections.abc import Sequence
from html import escape

from kn_ontology.contracts.corpus_graph import CorpusHub, CorpusKnowledgeGraph
from kn_ontology.corpus.graph import BookPublication, corpus_graph_bytes, hub_citations
from kn_ontology.corpus.links import CORPUS_GRAPH_FILENAME, book_folder
from kn_ontology.vault.metadata import CITATIONS, ascii_markdown, front_matter

from book_ocr.recovery.publication.vault.constants import TOC_FILENAME

CORPUS_INDEX = "index.md"
HUBS_DIRNAME = "hubs"


def corpus_notes(
    graph: CorpusKnowledgeGraph, publications: Sequence[BookPublication]
) -> dict[str, bytes]:
    folders = {book.source_sha256: book_folder(book.slug) for book in graph.books}
    lines = ["# Book corpus", "", "## Books", ""]
    lines.extend(
        f"- [{book.slug}]({folders[book.source_sha256]}/{TOC_FILENAME})" for book in graph.books
    )
    lines.extend(["", "## Shared concepts", ""])
    lines.extend(f"- [{_text(hub.label)}]({HUBS_DIRNAME}/{hub.hub_id}.md)" for hub in graph.hubs)
    if not graph.hubs:
        lines.append("No reviewed cross-book groups.")
    payload = {
        f"{HUBS_DIRNAME}/{hub.hub_id}.md": _hub_note(hub, folders, hub_citations(hub, publications))
        for hub in graph.hubs
    }
    payload[CORPUS_INDEX] = ("\n".join(lines) + "\n").encode("ascii")
    payload[CORPUS_GRAPH_FILENAME] = corpus_graph_bytes(graph)
    return payload


def _hub_note(hub: CorpusHub, folders: dict[str, str], citations: list[str]) -> bytes:
    lines = [f"# {_text(hub.label)}", "", "[Book corpus](../index.md)", ""]
    if hub.reference is not None:
        ref = hub.reference
        lines += [
            f"Reference scheme: {_text(ref.scheme_id)} ({_text(ref.publisher)}, {_text(ref.edition)})",
            f"Reference concept: {_text(ref.reference_id)}",
        ]
    if hub.decision is not None:
        lines += [
            f"Reviewer: {_text(hub.decision.reviewer)}",
            f"Reason: {_text(hub.decision.reason)}",
        ]
    lines += ["", "## Book concepts", ""]
    for member in sorted(hub.members, key=lambda row: (folders[row.source_sha256], row.note)):
        folder = folders[member.source_sha256]
        label = _text(f"{folder.split('/')[-1]} / {member.label}")
        kind = f" ({member.relation})" if member.relation else ""
        lines.append(f"- [{label}](../{folder}/{member.note}){kind}")
        evidence = dict.fromkeys(
            (page.page, note.file, note.anchor)
            for span in member.evidence
            if (page := span.page) is not None and (note := span.note) is not None
        )
        for page_number, file, anchor in evidence:
            lines.append(f"  - [PDF page {page_number}](../{folder}/{file}#^{anchor})")
    properties = front_matter({CITATIONS: citations}) if citations else ""
    return (properties + "\n".join(lines) + "\n").encode("ascii")


def _text(text: str) -> str:
    single_line = " ".join(text.split())
    return ascii_markdown(
        escape(single_line, quote=False)
        .replace("[", "&#91;")
        .replace("]", "&#93;")
        .replace("`", "&#96;")
        .replace("*", "&#42;")
        .replace("_", "&#95;")
        .replace("~", "&#126;")
    )
