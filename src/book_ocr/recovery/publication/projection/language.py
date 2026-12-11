"""The projected book's language when the operator does not declare one.

A cheap deterministic guess from the recovered text's script: the script with the most letters
decides. Cyrillic reads as `uk`, Latin as `en`, Han as `zh`, Han with Kana as `ja`, Hangul as
`ko`, and nothing as the undetermined tag. An operator who knows the book's language passes it
and this never runs.
"""

import re
from typing import Final

UNKNOWN_LANGUAGE = "und"
_CYRILLIC_BLOCK = (0x410, 0x44F)  # the Russian-Ukrainian common letters
_CYRILLIC_EXTRA = (0x401, 0x451, 0x404, 0x454, 0x406, 0x456, 0x407, 0x457, 0x490, 0x491)
# Built from code points, not literals: these letters are Latin look-alikes by design.
_SCRIPTS: Final = {
    "cyrillic": re.compile(
        f"[{chr(_CYRILLIC_BLOCK[0])}-{chr(_CYRILLIC_BLOCK[1])}{''.join(map(chr, _CYRILLIC_EXTRA))}]"
    ),
    "latin": re.compile(r"[A-Za-z]"),
    "han": re.compile(f"[{chr(0x4E00)}-{chr(0x9FFF)}{chr(0x3400)}-{chr(0x4DBF)}]"),
    "kana": re.compile(f"[{chr(0x3040)}-{chr(0x30FF)}]"),
    "hangul": re.compile(f"[{chr(0xAC00)}-{chr(0xD7A3)}]"),
}
_LANGUAGE: Final = {"cyrillic": "uk", "latin": "en", "han": "zh", "kana": "ja", "hangul": "ko"}


def detect_language(text: str, default: str | None = None) -> str:
    """The declared default, else the language of the script with the most letters."""
    if default:
        return default
    counts = {script: len(pattern.findall(text)) for script, pattern in _SCRIPTS.items()}
    if counts["kana"]:
        counts["kana"] += counts.pop("han")  # Japanese mixes Kana with Han
    script, count = max(counts.items(), key=lambda item: item[1])
    return _LANGUAGE[script] if count else UNKNOWN_LANGUAGE
