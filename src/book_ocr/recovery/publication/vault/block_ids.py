"""Block ids where Obsidian files them.

Obsidian files a block id written on a line of its own under the Markdown section
directly above it, and keeps one id per section: a later id on the same section
replaces the earlier one. A page anchor must open its page, so it sits on an empty
carrier section of its own just before the page's first block. A numbered item's id
follows the item and lands on its last section; when that section already carries an
id, the item's id gets a carrier too. Checked against Obsidian 1.15.1 in record 0065.
"""

from typing import Final

# An empty HTML block: Obsidian indexes it as a section and renders it zero pixels high.
ANCHOR_CARRIER: Final = "<div></div>"


class BlockIds:
    """A note's chunks in order, with no two ids on one section."""

    def __init__(self) -> None:
        self.chunks: list[str] = []
        self._free = False

    def text(self, chunk: str) -> None:
        """Content: its last section can take the next item id."""
        if chunk:
            self.chunks.append(chunk)
            self._free = True

    def page(self, name: str) -> None:
        """A page anchor, on its own carrier before the page's first block."""
        self._carried(name)

    def item(self, name: str, *, rendered: bool = True) -> None:
        """A numbered item's id, on the item's last section when that section has none.

        An item that rendered nothing gets a carrier where it stands, never the section
        of the item before it.
        """
        if rendered and self._free:
            self.chunks.append(f"^{name}")
            self._free = False
        else:
            self._carried(name)

    def markdown(self) -> str:
        return "\n\n".join(self.chunks)

    def _carried(self, name: str) -> None:
        self.chunks.extend((ANCHOR_CARRIER, f"^{name}"))
        self._free = False
