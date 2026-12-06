"""What the book's apparatus and passages claim, before any claim is accepted.

A reader proposes claims with their printed spans. `assemble` decides which claims the evidence
supports and turns the rest into review proposals.
"""

from dataclasses import dataclass, field

from book_ocr.contracts.markers import MARKER
from book_ocr.contracts.ontology import ConceptSource, EvidenceRole, EvidenceSpan, RelationKind
from book_ocr.knowledge.ontology.source import SourceDoc


@dataclass(frozen=True, slots=True)
class Span:
    """A printed span of one projected document.

    ``cuts`` are ``[start, end)`` ranges the text leaves out: a hyphen and line break where a
    printed line wraps inside a word. Evidence and taint still cover the whole span.
    """

    doc: SourceDoc
    start: int
    end: int
    cuts: tuple[tuple[int, int], ...] = ()

    @property
    def text(self) -> str:
        if not self.cuts:
            return self.doc.text[self.start : self.end]
        pieces: list[str] = []
        cursor = self.start
        for left, right in self.cuts:
            pieces.append(self.doc.text[cursor:left])
            cursor = right
        pieces.append(self.doc.text[cursor : self.end])
        return "".join(pieces)

    @property
    def tainted(self) -> bool:
        return self.doc.tainted(self.start, self.end)

    @property
    def readable(self) -> str:
        """The text with each unresolved token kept, so a proposal preserves the source."""
        return " ".join(self.text.split())

    def evidence(self, role: EvidenceRole, method: str) -> list[EvidenceSpan]:
        return self.doc.evidence(self.start, self.end, role, method)


def trimmed(doc: SourceDoc, start: int, end: int, edge: str = " \t\r\n") -> Span:
    """The span without the characters in ``edge`` at either end."""
    while start < end and doc.text[start] in edge:
        start += 1
    while end > start and doc.text[end - 1] in edge:
        end -= 1
    return Span(doc, start, end)


def masked(text: str) -> str:
    """The text with every marker token turned to letters of the same length."""
    return MARKER.sub(lambda match: "x" * len(match.group()), text)


def unmarked(text: str) -> str:
    """The text with every marker token read as one letter, for shape checks only."""
    return MARKER.sub("x", text)


@dataclass(slots=True)
class Locator:
    """One printed page an index line names."""

    printed: str
    pdf_page: int | None
    span: Span
    heading: str
    subentry: str = ""
    fitted: bool = False


@dataclass(slots=True)
class TermClaim:
    """A term the book prints as a term: a glossary headword or an index heading."""

    label: Span
    source: ConceptSource
    method: str
    definition: Span | None = None
    entry: Span | None = None
    locators: list[Locator] = field(default_factory=list)
    sense: int | None = None


@dataclass(frozen=True, slots=True)
class AliasClaim:
    """``alias`` names the concept that ``owner`` names, or the one ``claim`` defines."""

    alias: Span
    owner: Span
    method: str
    claim: TermClaim | None = None


@dataclass(frozen=True, slots=True)
class RelationClaim:
    """``subject`` ``kind`` ``obj`` as printed in ``statement``."""

    kind: RelationKind
    subject: Span
    obj: Span
    statement: Span
    method: str
    claim: TermClaim | None = None


@dataclass(slots=True)
class Claims:
    """Every claim one reading pass found."""

    terms: list[TermClaim] = field(default_factory=list)
    aliases: list[AliasClaim] = field(default_factory=list)
    relations: list[RelationClaim] = field(default_factory=list)

    def extend(self, other: "Claims") -> None:
        self.terms.extend(other.terms)
        self.aliases.extend(other.aliases)
        self.relations.extend(other.relations)
