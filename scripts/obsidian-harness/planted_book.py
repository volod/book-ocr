"""Planted vaults for the Obsidian app harness: synthetic pages only, never a real book.

Builds the library's planted ontology book, renders it in the four ontology profiles, and plants
one failure of each kind the harness must report: a malformed formula, a broken anchor, a tag
dictionary with a cycle, Turtle that does not parse, an unquoted Ontomark link, a figure anchor
that a page anchor on the next line shadows in Obsidian's block index, and a page anchor with
no carrier, which Obsidian files on the previous page. The core vault also carries a valid
twin of each app item, so a check that passes everything is caught.
Writes plants.json: the planted items, the verdict each must get, and for a planted failure the
evidence its failure must carry, so a failure for another reason (a timeout) is not counted.

Usage: python planted_book.py <out-dir>
"""

import json
import re
import shutil
import sys
from pathlib import Path

from book_ocr.knowledge import build_knowledge_graph, build_ontology
from book_ocr.recovery.publication.vault.block_ids import ANCHOR_CARRIER
from book_ocr.recovery.publication.vault.build import RenderOptions, build_vault
from book_ocr.knowledge.vault.metadata import OntologyProfile
from book_ocr.recovery.review.build import build_review_queue
from book_ocr.recovery.document.structure.build import build_structure
from book_ocr.testing import ontology_pages

PROFILES = tuple(OntologyProfile)
PLANT_NOTE = "content/9001_harness-plants.md"
FIGURE = "assets/harness-plants/figure-p-1.png"
CYCLE = ("bocr/native/orbit", "bocr/native/circular-orbit")
VIEW_KINDS = frozenset({"dictionary", "turtle", "links"})
BROKEN_TURTLE = '\n<urn:harness:broken> <urn:harness:p> "unterminated .\n'

# The planted note: every planted page opens on the renderer's carrier, as a rendered note does;
# ^p9011 (P14) and ^p9014 (P16) keep the layout Obsidian misfiles.
PLANT_NOTE_TEMPLATE = Path(__file__).with_name("plant-note.md.in")


def _item(id_: str, session: str, kind: str, expect: str, **extra: object) -> dict[str, object]:
    checklist = "view" if kind in VIEW_KINDS else "app"
    return {
        "id": id_,
        "session": session,
        "kind": kind,
        "checklist": checklist,
        "expect": expect,
        **extra,
    }


APP_PLANTS = (
    _item("P01", "core-plant", "display-math", "pass", anchor="p9001"),
    _item(
        "P02",
        "core-plant",
        "display-math",
        "fail",
        anchor="p9002",
        plant="malformed formula",
        reason='"math_errors":1',
    ),
    _item("P03", "core-plant", "inline-math", "pass", anchor="p9003"),
    _item("P04", "core-plant", "html-table", "pass", anchor="p9004"),
    _item("P05", "core-plant", "markdown-table", "pass", anchor="p9005"),
    _item("P06", "core-plant", "figure-embed", "pass", anchor="p9006"),
    _item("P07", "core-plant", "cross-reference", "pass", anchor="p9007"),
    _item(
        "P08",
        "core-plant",
        "cross-reference",
        "fail",
        anchor="p9008",
        plant="broken anchor",
        reason="#^fig-p-9",
    ),
    _item("P09", "core-plant", "pdf-page-link", "pass", anchor="p9009", pdf_page=3),
    _item("P10", "core-plant", "page-fallback", "pass", anchor="p9009", pdf_page=3),
    _item(
        "P14",
        "core-plant",
        "cross-reference",
        "fail",
        anchor="p9011",
        plant="figure anchor followed directly by a page anchor",
        reason="#^fig-p-2",
    ),
    _item("P15", "core-plant", "cross-reference", "pass", anchor="p9013"),
    _item(
        "P16",
        "core-plant",
        "page-anchor",
        "fail",
        anchor="p9014",
        plant="page anchor before its page without a carrier",
        reason='"page_anchor_lands_on_page":false',
    ),
    _item("P17", "core-plant", "page-anchor", "pass", anchor="p9015"),
)


def planted_run(out: Path) -> Path:
    library = out / "library"
    library.mkdir(parents=True)
    run = ontology_pages.ontology_run(
        ontology_pages.ontology_pdf(library / "planted.pdf"), out / "runs"
    )
    build_review_queue(run)
    build_structure(run)
    build_ontology(run)
    build_knowledge_graph(run, language="en")
    return run


def render_profiles(run: Path, vaults: Path) -> None:
    for profile in PROFILES:
        options = RenderOptions(
            output=vaults / profile.value,
            source_policy="copy",
            page_fallback=True,
            ontology_profile=profile,
        )
        build_vault(run, options)


def plant_app_items(vault: Path) -> None:
    figure = vault / FIGURE
    figure.parent.mkdir(parents=True)
    shutil.copyfile(vault / "source" / "pages" / "pdf0001_p1.png", figure)
    text = PLANT_NOTE_TEMPLATE.read_text(encoding="utf-8")
    text = text.replace("FIGURE", FIGURE).replace("CARRIER", ANCHOR_CARRIER)
    (vault / PLANT_NOTE).write_text(text, encoding="utf-8")


def plant_cycle(vault: Path) -> None:
    path = vault / "tow" / "tag-dictionary.json"
    entries = json.loads(path.read_text(encoding="utf-8"))
    first, second = CYCLE
    entries[first]["broader"] = [second]
    entries[second]["broader"] = [first]
    path.write_text(json.dumps(entries, indent=2), encoding="utf-8")


def plant_turtle(vault: Path) -> None:
    with (vault / "ontology" / "book.ttl").open("a", encoding="utf-8") as handle:
        handle.write(BROKEN_TURTLE)


def plant_unquoted(vault: Path) -> str:
    """Unquote the first subclass-of link list; return that concept's id."""
    quoted = re.compile(r'^subclass-of: \["(\[\[[^"\]]+\]\])"\]$', re.MULTILINE)
    for note in sorted((vault / "concepts").glob("*.md")):
        text = note.read_text(encoding="utf-8")
        match = quoted.search(text)
        if match is None:
            continue
        note.write_text(quoted.sub(f"subclass-of: {match.group(1)}", text, count=1), "utf-8")
        concept = re.search(r'^bocr_concept_id: "([^"]+)"$', text, re.MULTILINE)
        if concept is None:
            break
        return concept.group(1)
    raise SystemExit("no concept with a subclass-of link list to plant")


def build(out: Path) -> dict[str, object]:
    run = planted_run(out)
    vaults = out / "vaults"
    render_profiles(run, vaults)
    sessions = {"core-plant": "core", "tag-cycle": "tag-ontology"}
    sessions |= {"oo-badturtle": "open-ontologies", "onto-unquoted": "ontomark"}
    for session, profile in sessions.items():
        shutil.copytree(vaults / profile, out / session, symlinks=True)
    plant_app_items(out / "core-plant")
    plant_cycle(out / "tag-cycle")
    plant_turtle(out / "oo-badturtle")
    concept = plant_unquoted(out / "onto-unquoted")
    items = [
        *APP_PLANTS,
        _item(
            "P11",
            "tag-cycle",
            "dictionary",
            "fail",
            plant="dictionary with a cycle",
            reason="Cycle in broader",
        ),
        _item(
            "P12",
            "oo-badturtle",
            "turtle",
            "fail",
            plant="Turtle that does not parse",
            reason="Parser error",
        ),
        _item(
            "P13",
            "onto-unquoted",
            "links",
            "fail",
            concept_id=concept,
            plant="unquoted Ontomark link",
            reason='"note_bad":["subclass-of"]',
        ),
    ]
    shutil.rmtree(vaults)
    return {"sessions": {name: str(out / name) for name in sessions}, "items": items}


def main() -> None:
    out = Path(sys.argv[1]).resolve()
    if out.exists():
        raise SystemExit(f"refusing to overwrite {out}")
    manifest = build(out)
    (out / "plants.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(out / "plants.json")


if __name__ == "__main__":
    main()
