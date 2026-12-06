"""Reading proposals and block groups shared by the ledger assembly paths."""

from dataclasses import dataclass

from book_ocr.recovery.recognition.engines.protocol import Proposed


@dataclass(frozen=True)
class Tagged:
    stage: str
    engine: str
    model: str | None
    variant: str
    proposed: Proposed


@dataclass(frozen=True)
class Assembly:
    members: tuple[Tagged, ...]
    paragraph: bool
    kind: str | None
