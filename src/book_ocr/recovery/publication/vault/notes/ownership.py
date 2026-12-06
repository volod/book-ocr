"""Which structure node owns each block of the book, in reading order.

A block belongs to the deepest node whose heading it follows. A node's page
range ends on the page before the heading that closes it, so the top of that
page, above the closing heading, is still the node's text: a sentence that
crosses the page break stays with the section where it starts. Furniture on a
page stays with the section that owns the page's text, and a failed page goes
to the deepest node its page range covers.
"""

from book_ocr.contracts.structure import DocumentStructure, StructureNode
from book_ocr.recovery.publication.vault.constants import FURNITURE_ROLES
from book_ocr.recovery.publication.vault.types import RenderBlock


def block_owners(
    blocks: list[RenderBlock], structure: DocumentStructure
) -> tuple[list[StructureNode], dict[str, int]]:
    """Each block's owning node, and every node's depth by id."""
    nodes = _walk(structure.hierarchy)
    depth = _depths(structure.hierarchy)
    index = {
        block.block_id: (block.pdf_page, block.reading_order) for block in blocks if block.block_id
    }
    closers = _closers(structure.hierarchy)
    owners = [_owner(block, nodes, depth, index, closers) for block in blocks]
    return _move_furniture(blocks, owners), depth


def _owner(
    block: RenderBlock,
    nodes: list[StructureNode],
    depth: dict[str, int],
    index: dict[str, tuple[int, int]],
    closers: dict[int, StructureNode],
) -> StructureNode:
    if block.failed:
        return _deepest(nodes, depth, block.pdf_page)
    started = [node for node in nodes if _covers(node, block, index, closers)]
    if not started:
        return nodes[0]
    return max(started, key=lambda node: _rank(node, depth, index))


def _covers(
    node: StructureNode,
    block: RenderBlock,
    index: dict[str, tuple[int, int]],
    closers: dict[int, StructureNode],
) -> bool:
    if block.pdf_page < node.pdf_start:
        return False
    if block.pdf_page > node.pdf_end and not _before_closer(node, block, index, closers):
        return False
    if not node.block_id or node.block_id not in index:
        return True
    return (block.pdf_page, block.reading_order) >= index[node.block_id]


def _before_closer(
    node: StructureNode,
    block: RenderBlock,
    index: dict[str, tuple[int, int]],
    closers: dict[int, StructureNode],
) -> bool:
    """The block is on the page right after the node's range, above the heading that closed it."""
    closer = closers.get(id(node))
    if closer is None or not closer.block_id or closer.block_id not in index:
        return False
    if closer.pdf_start != node.pdf_end + 1 or block.pdf_page != closer.pdf_start:
        return False
    return (block.pdf_page, block.reading_order) < index[closer.block_id]


def _deepest(nodes: list[StructureNode], depth: dict[str, int], pdf_page: int) -> StructureNode:
    covering = [node for node in nodes if node.pdf_start <= pdf_page <= node.pdf_end]
    if not covering:
        return nodes[0]
    return max(covering, key=lambda node: _rank(node, depth, {}))


def _rank(
    node: StructureNode, depth: dict[str, int], index: dict[str, tuple[int, int]]
) -> tuple[int, int, int]:
    """Deeper wins. A later sibling wins a tie, so its heading takes the blocks after it."""
    start = index.get(node.block_id or "", (node.pdf_start, -1))
    return (depth[node.node_id], start[0], start[1])


def _move_furniture(blocks: list[RenderBlock], owners: list[StructureNode]) -> list[StructureNode]:
    result = list(owners)
    groups: dict[int, list[int]] = {}
    for index, block in enumerate(blocks):
        groups.setdefault(block.pdf_page, []).append(index)
    for indexes in groups.values():
        _attach(blocks, result, indexes)
    return result


def _attach(blocks: list[RenderBlock], owners: list[StructureNode], indexes: list[int]) -> None:
    content = [index for index in indexes if _content(blocks[index])]
    if not content:
        return
    for index in indexes:
        if _content(blocks[index]):
            continue
        earlier = [item for item in content if item <= index]
        owners[index] = owners[earlier[-1] if earlier else content[0]]


def _content(block: RenderBlock) -> bool:
    return block.role not in FURNITURE_ROLES and not block.failed


def _closers(root: StructureNode) -> dict[int, StructureNode]:
    """Each node's closing heading: the next node in document order outside its subtree.

    Keyed by object identity: a scan that repeats a run of pages repeats node ids.
    """
    order = _walk(root)
    closers: dict[int, StructureNode] = {}
    for number, node in enumerate(order):
        after = number + len(_walk(node))
        if after < len(order):
            closers[id(node)] = order[after]
    return closers


def _walk(node: StructureNode) -> list[StructureNode]:
    found = [node]
    for child in node.children:
        found.extend(_walk(child))
    return found


def _depths(node: StructureNode) -> dict[str, int]:
    found: dict[str, int] = {}

    def visit(current: StructureNode, depth: int) -> None:
        found[current.node_id] = depth
        for child in current.children:
            visit(child, depth + 1)

    visit(node, 0)
    return found
