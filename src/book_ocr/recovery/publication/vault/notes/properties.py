"""The properties (YAML front matter) of a content note and of the contents note.

Only the fields a vault or a later retrieval pass reads. Printed pages stay strings so a roman
numeral is not read as a number. The citation and the extended name keep the book's own script.
"""

import json
from dataclasses import dataclass

CITATION_PROPERTY = "citation"
EXTENDED_NAME_PROPERTY = "extended_name"


@dataclass(frozen=True, slots=True)
class NoteProperties:
    """What one note's front matter says."""

    book: str
    node_id: str
    pdf_start: int
    pdf_end: int
    printed_start: str | None
    printed_end: str | None
    review_count: int
    citation: str = ""
    extended_name: str = ""


def front_matter(props: NoteProperties) -> str:
    """The note's YAML front matter, between `---` lines."""
    rows = ["---", f"book: {json.dumps(props.book)}"]
    if props.citation:
        rows.append(f"{CITATION_PROPERTY}: {yaml_text(props.citation)}")
        rows.append(f"{EXTENDED_NAME_PROPERTY}: {yaml_text(props.extended_name)}")
    rows += [
        f"node_id: {json.dumps(props.node_id)}",
        f"pdf_start: {props.pdf_start}",
        f"pdf_end: {props.pdf_end}",
        f"printed_start: {_yaml(props.printed_start)}",
        f"printed_end: {_yaml(props.printed_end)}",
        f"review_count: {props.review_count}",
        "---",
    ]
    return "\n".join(rows)


def yaml_text(value: str) -> str:
    """A YAML double-quoted scalar that keeps non-ASCII letters as they are."""
    return json.dumps(value, ensure_ascii=False)


def read_yaml_text(raw: str) -> str | None:
    """The string a `yaml_text` scalar holds, or None when the value is not one."""
    try:
        value = json.loads(raw)
    except json.JSONDecodeError:
        return None
    return value if isinstance(value, str) else None


def _yaml(value: str | None) -> str:
    if value is None:
        return "null"
    return json.dumps(value)
