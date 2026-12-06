"""The vault's flow record: every item's kind, fragments, joins, moves, and flags.

`metadata/flow.json` names block ids, PDF pages, and regions. It carries no
recovered text. A flagged item is one the builder kept apart because it could
not settle a join or a move; the reviewer reads it at its fragments' regions.
"""

import json
from dataclasses import dataclass, field

from book_ocr.recovery.publication.vault.constants import CONTENT_DIRNAME
from book_ocr.recovery.publication.vault.types import FlowEntry, RenderBlock, VaultFile


@dataclass
class FlowTotals:
    """Joins by kind, moved assets by kind, and flags, over one vault."""

    items: int = 0
    joins: dict[str, int] = field(default_factory=dict)
    moved: dict[str, int] = field(default_factory=dict)
    flags: dict[str, int] = field(default_factory=dict)

    def as_dict(self) -> dict[str, object]:
        """The counts in a stable key order."""
        return {
            "items": self.items,
            "joins": dict(sorted(self.joins.items())),
            "moved": dict(sorted(self.moved.items())),
            "flags": dict(sorted(self.flags.items())),
        }


def attach_flow(files: list[VaultFile], entries: list[FlowEntry]) -> None:
    """Each flow item belongs to the note that renders its first fragment."""
    owner = {id(block): file for file in files for unit in file.units for block in unit.blocks}
    for entry in entries:
        file = owner.get(id(entry.blocks[0])) if entry.blocks else None
        if file is not None:
            file.flow.append(entry)


def flow_totals(files: list[VaultFile]) -> FlowTotals:
    """What the flow builder did across the vault."""
    totals = FlowTotals()
    for file in files:
        for entry in file.flow:
            totals.items += 1
            for join in entry.joins:
                totals.joins[join] = totals.joins.get(join, 0) + 1
            if entry.moved:
                totals.moved[entry.kind] = totals.moved.get(entry.kind, 0) + 1
            for flag in entry.flags:
                totals.flags[flag] = totals.flags.get(flag, 0) + 1
    return totals


def flow_line(totals: FlowTotals) -> str:
    """One log line: joins, moves, and flags."""
    joins = sum(totals.joins.values())
    moved = sum(totals.moved.values())
    flags = sum(totals.flags.values())
    return f"flow {totals.items} items, {joins} joins, {moved} moved, {flags} flagged"


def flow_record(files: list[VaultFile]) -> bytes:
    """`metadata/flow.json`: one row per flow item in reading order, then the totals."""
    rows = [_row(file, entry) for file in files for entry in file.flow]
    payload = {"counts": flow_totals(files).as_dict(), "items": rows}
    text = json.dumps(payload, ensure_ascii=True, separators=(",", ":"), sort_keys=True)
    return (text + "\n").encode("ascii")


def _row(file: VaultFile, entry: FlowEntry) -> dict[str, object]:
    return {
        "kind": entry.kind,
        "note": f"{CONTENT_DIRNAME}/{file.stem}.md",
        "joins": list(entry.joins),
        "moved": entry.moved,
        "flags": list(entry.flags),
        "fragments": [_fragment(block) for block in entry.blocks],
    }


def _fragment(block: RenderBlock) -> dict[str, object]:
    region = block.region
    box = None if region is None else [region.x0, region.y0, region.x1, region.y1]
    return {"block_id": block.block_id, "pdf_page": block.pdf_page, "region": box}
