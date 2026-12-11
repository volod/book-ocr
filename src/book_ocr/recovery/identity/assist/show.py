"""How a field and an agent's reading of it are shown to the operator."""

from book_ocr.contracts.identity import Bibliographic, Evidence, FieldName, FieldValue
from book_ocr.recovery.identity.assist.judge import Judged

NOTHING = "(none)"


def describe(bib: Bibliographic, name: FieldName) -> str:
    """The field's value with its source and the page that shows it."""
    if name == "creators":
        shown = [f"{c.name} ({c.role}; {c.provenance}{_page(c.evidence)})" for c in bib.creators]
        return "; ".join(shown) or NOTHING
    value: FieldValue | None
    if name == "isbn":
        value = next((i for i in bib.isbns if i.normalized == bib.primary_isbn), None)
    else:
        value = getattr(bib, name)
    if value is None:
        return NOTHING
    note = f"; {value.note}" if value.note else ""
    return f"{value.value!r} ({value.provenance}{_page(value.evidence)}{note})"


def note_of(judged: Judged) -> str:
    """Where the agent's value was read, or why it was refused."""
    if judged.read_from == "refused":
        return f"refused: {judged.reason}"
    if judged.read_from == "image":
        return "read from the page image only; enters only if you accept it"
    return "the recovered text confirms it"


def _page(evidence: list[Evidence]) -> str:
    first = evidence[0] if evidence else None
    if first is None or first.pdf_page is None:
        return ""
    quote = f': "{first.quote}"' if first.quote else ""
    return f", PDF {first.pdf_page}{quote}"
