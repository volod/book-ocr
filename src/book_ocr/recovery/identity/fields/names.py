"""Personal names: the family name a citation uses, and whether a block names editors.

`Wertz, James R.` and `James R. Wertz` both give `Wertz`; `Ivanenko P. I.` (family first,
initials after) and `P. I. Ivanenko` both give `Ivanenko`. A name in a script without letter
case keeps its whole printed form as the family name.
"""

import re

from book_ocr.recovery.identity.words import is_unspaced

_INITIAL = re.compile(r"^\w{1,2}\.(?:-?\w{1,2}\.)*$")
_SUFFIX = frozenset({"jr", "jr.", "sr", "sr.", "ii", "iii", "iv", "phd", "ph.d."})
_EDITOR = re.compile(
    r"\b(edited by|editors?|eds?\.|ed\. by|herausgegeben|hrsg\.?|sous la direction|"
    r"a cura di|editado por|organizado por|pod redakcj\w*|"
    "\u0437\u0430 \u0440\u0435\u0434|"  # Ukrainian "za red" (edited by)
    "\u043f\u0456\u0434 \u0440\u0435\u0434\u0430\u043a\u0446\u0456\u0454\u044e|"  # pid redaktsiieiu
    "\u043f\u043e\u0434 \u0440\u0435\u0434)",  # Russian "pod red"
    re.IGNORECASE,
)
_ROLE_WORDS = re.compile(r"\b(edited by|ed\. by|by|editors?|eds?\.)\s*", re.IGNORECASE)
_NAME_TOKEN = re.compile(r"^[^\W\d_][\w'.-]*$")
MAX_NAME_TOKENS = 5
MAX_NAME_CHARS = 48
UNSPACED_NAME = (2, 4)  # characters of a Han personal name


def split_name(name: str) -> tuple[str, str]:
    """The family and given parts of one printed personal name."""
    text = " ".join(name.replace("\u00a0", " ").split()).strip(" ,;")
    if "," in text:
        family, given = (part.strip() for part in text.split(",", 1))
        return family, given
    tokens = [token for token in text.split() if token.casefold() not in _SUFFIX]
    if not tokens:
        return text, ""
    if len(tokens) == 1 or all(is_unspaced(char) for char in tokens[0]):
        return text, ""
    if not _INITIAL.match(tokens[0]) and all(_INITIAL.match(token) for token in tokens[1:]):
        return tokens[0], " ".join(tokens[1:])
    family_index = max(i for i, token in enumerate(tokens) if not _INITIAL.match(token))
    family = tokens[family_index]
    given = " ".join(tokens[:family_index] + tokens[family_index + 1 :])
    return family, given


def names_editors(text: str) -> bool:
    """Whether ``text`` says the names around it are editors."""
    return _EDITOR.search(text) is not None


def strip_roles(text: str) -> str:
    """The text without a leading `by` or `edited by` and without editor labels."""
    return _ROLE_WORDS.sub("", _EDITOR.sub("", text)).strip(" ,;:()")


def looks_like_name(text: str) -> bool:
    """Two to five name-shaped tokens with no digits: a personal name, not a sentence. A name in
    a script written without spaces, such as Han, is two to four of its characters."""
    if (
        all(is_unspaced(char) for char in text)
        and UNSPACED_NAME[0] <= len(text) <= UNSPACED_NAME[1]
    ):
        return True
    tokens = text.split()
    if not 2 <= len(tokens) <= MAX_NAME_TOKENS or len(text) > MAX_NAME_CHARS:
        return False
    if not all(_NAME_TOKEN.match(token) for token in tokens):
        return False
    return all(token[0].isupper() for token in tokens if token[0].isalpha())


def split_names(text: str) -> list[str]:
    """The names of one responsibility statement: separated by commas, `and`, `&`, or `;`."""
    cleaned = strip_roles(text)
    parts = re.split(r"\s*(?:;|,|&|\band\b|\bund\b|\bet\b|\bi\b|\u0442\u0430)\s*", cleaned)
    return [part.strip() for part in parts if part.strip()]
