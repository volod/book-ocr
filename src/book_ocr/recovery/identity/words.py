"""Words of any script, normalized so two readings of one page split the same way.

Text is NFKC-normalized and case-folded, then split into runs of letters and digits. A script
written without spaces between words (Han, Kana, Thai, Lao, Khmer, Myanmar) has no word
boundary to find, so each of its characters counts as one word.
"""

import re
import unicodedata

_WORD = re.compile(r"[^\W_]+")
# Scripts written without spaces: CJK ideographs and extensions, Kana, Hangul is spaced and
# stays out, Thai, Lao, Myanmar, Khmer.
_UNSPACED = re.compile(
    "["
    "\u0e00-\u0e7f"  # Thai
    "\u0e80-\u0eff"  # Lao
    "\u1000-\u109f"  # Myanmar
    "\u1780-\u17ff"  # Khmer
    "\u3040-\u30ff"  # Hiragana and Katakana
    "\u3400-\u4dbf"  # CJK extension A
    "\u4e00-\u9fff"  # CJK unified ideographs
    "\uf900-\ufaff"  # CJK compatibility ideographs
    "]"
)


def normalize(text: str) -> str:
    """NFKC and case folding: the form every comparison uses."""
    return unicodedata.normalize("NFKC", text).casefold()


def words(text: str) -> list[str]:
    """The normalized words of ``text``; each character of an unspaced script is a word."""
    found: list[str] = []
    for run in _WORD.findall(normalize(text)):
        if _UNSPACED.search(run) is None:
            found.append(run)
            continue
        found.extend(_split_unspaced(run))
    return found


def is_unspaced(word: str) -> bool:
    """Whether ``word`` is one character of a script written without spaces."""
    return len(word) == 1 and _UNSPACED.match(word) is not None


def _split_unspaced(run: str) -> list[str]:
    parts: list[str] = []
    buffer = ""
    for char in run:
        if _UNSPACED.match(char):
            if buffer:
                parts.append(buffer)
                buffer = ""
            parts.append(char)
        else:
            buffer += char
    if buffer:
        parts.append(buffer)
    return parts
