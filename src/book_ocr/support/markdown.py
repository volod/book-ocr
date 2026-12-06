"""Markdown heading anchors, resolved the way a Git host and an Obsidian vault resolve them.

Both the documentation link check and the reading-vault check read fragments through here.
"""

import re
from pathlib import Path

_HEADING = re.compile(r"^(#{1,6}) (.+)$")


def heading_anchor(title: str) -> str:
    """Return the common Git-host slug for one heading."""
    text = title.replace("`", "").strip().lower()
    return re.sub(r"\s", "-", re.sub(r"[^\w\s-]", "", text))


def anchors(path: Path) -> set[str]:
    """Return every heading fragment, including numbered duplicate fragments."""
    found: set[str] = set()
    fenced = False
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.lstrip().startswith("```"):
            fenced = not fenced
            continue
        matched = _HEADING.match(line) if not fenced else None
        if not matched:
            continue
        base = heading_anchor(matched.group(2))
        anchor = base
        repeat = 0
        while anchor in found:
            repeat += 1
            anchor = f"{base}-{repeat}"
        found.add(anchor)
    return found
