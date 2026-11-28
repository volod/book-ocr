"""The projected book's language when the operator does not declare one.

A cheap deterministic guess from the recovered text's script: Ukrainian-specific letters or any
Cyrillic read as `uk`, Latin as `en`, nothing as the undetermined tag. An operator who knows the
book's language passes it and this never runs.
"""

import re

UNKNOWN_LANGUAGE = "und"
# Built from code points, not literals: these letters are Latin look-alikes by design.
_UKRAINIAN_CHARS = frozenset(map(chr, (0x456, 0x457, 0x454, 0x491, 0x406, 0x407, 0x404, 0x490)))
_CYRILLIC_BLOCK = (0x410, 0x44F)  # the Russian-Ukrainian common letters
_CYRILLIC_EXTRA = (0x401, 0x451, 0x404, 0x454, 0x406, 0x456, 0x407, 0x457, 0x490, 0x491)
_CYRILLIC = re.compile(
    f"[{chr(_CYRILLIC_BLOCK[0])}-{chr(_CYRILLIC_BLOCK[1])}{''.join(map(chr, _CYRILLIC_EXTRA))}]"
)
_LATIN = re.compile(r"[A-Za-z]")


def detect_language(text: str, default: str | None = None) -> str:
    """The declared default, else a script-based guess at the text's language."""
    if default:
        return default
    if any(char in _UKRAINIAN_CHARS for char in text):
        return "uk"
    if _CYRILLIC.search(text):
        return "uk"
    if _LATIN.search(text):
        return "en"
    return UNKNOWN_LANGUAGE
