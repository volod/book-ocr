"""Character and word edit distance, and the missing and duplicated word counts.

Missing words are the reference words absent from the hypothesis multiset. Duplicated words are
the hypothesis words beyond that multiset, whether a repeated reference word or a word the
reference never had. Character and word error are the edit distance divided by the reference
length, and neither total includes a dangerous-substitution penalty.
"""

from collections.abc import Sequence
from dataclasses import dataclass


@dataclass(frozen=True)
class TextScore:
    """Error rates for one page. Rates are None when the reference side is empty."""

    character_error_rate: float | None
    word_error_rate: float | None
    missing_words: int
    duplicated_words: int
    reference_chars: int
    reference_words: int


def text_score(reference: str, hypothesis: str) -> TextScore:
    """Character error, word error, and the two word-multiset counts."""
    ref_words = reference.split()
    hyp_words = hypothesis.split()
    missing, duplicated = _multiset_delta(ref_words, hyp_words)
    return TextScore(
        character_error_rate=_rate(edit_distance(reference, hypothesis), len(reference)),
        word_error_rate=_rate(edit_distance(ref_words, hyp_words), len(ref_words)),
        missing_words=missing,
        duplicated_words=duplicated,
        reference_chars=len(reference),
        reference_words=len(ref_words),
    )


def edit_distance(reference: Sequence[str], hypothesis: Sequence[str]) -> int:
    """Levenshtein distance. A string is a sequence of characters.

    A common prefix and suffix never change the distance, so they are trimmed first.
    """
    if reference == hypothesis:
        return 0
    head = _common_prefix(reference, hypothesis)
    tail = _common_suffix(reference[head:], hypothesis[head:])
    reference = reference[head : len(reference) - tail]
    hypothesis = hypothesis[head : len(hypothesis) - tail]
    if len(reference) < len(hypothesis):
        reference, hypothesis = hypothesis, reference
    previous = list(range(len(hypothesis) + 1))
    for index, left in enumerate(reference, 1):
        current = [index]
        for inner, right in enumerate(hypothesis, 1):
            current.append(
                min(
                    previous[inner] + 1,
                    current[inner - 1] + 1,
                    previous[inner - 1] + (left != right),
                )
            )
        previous = current
    return previous[-1]


# One byte per cell of the alignment grid: the step the backtrace takes from that cell.
_EQ, _SUB, _DEL, _INS = 0, 1, 2, 3
_STEPS = {_EQ: "eq", _SUB: "sub", _DEL: "del", _INS: "ins"}


def alignment(reference: str, hypothesis: str) -> list[tuple[str, int, int]]:
    """Edit script as ``(op, ref_index, hyp_index)``. An absent side uses ``-1``.

    Equal cost prefers a substitution over a deletion plus an insertion, so a one-character
    change is one substitution. Identical strings are one equal step per character.

    The backtrace runs from the end and prefers an equal step, then a substitution, then a
    deletion, then an insertion. The forward pass records that choice for every cell in one
    byte and keeps only two rows of costs, so a page of several thousand characters aligns in
    megabytes rather than gigabytes. A common suffix is a run of equal steps from the end, so it
    is aligned directly.
    """
    if reference == hypothesis:
        return [("eq", index, index) for index in range(len(reference))]
    tail = _common_suffix(reference, hypothesis)
    left_size, right_size = len(reference) - tail, len(hypothesis) - tail
    steps = _steps(reference[:left_size], hypothesis[:right_size])
    cols = right_size + 1
    script = [("eq", left_size + k, right_size + k) for k in range(tail - 1, -1, -1)]
    left, right = left_size, right_size
    while left or right:
        step = steps[left * cols + right]
        if step == _DEL:
            script.append(("del", left - 1, -1))
            left -= 1
        elif step == _INS:
            script.append(("ins", -1, right - 1))
            right -= 1
        else:
            script.append((_STEPS[step], left - 1, right - 1))
            left, right = left - 1, right - 1
    script.reverse()
    return script


def _steps(reference: str, hypothesis: str) -> bytearray:
    """The backtrace step from every cell, row-major over ``len + 1`` columns."""
    cols = len(hypothesis) + 1
    steps = bytearray([_INS]) * ((len(reference) + 1) * cols)
    previous = list(range(cols))
    for left in range(1, len(reference) + 1):
        char = reference[left - 1]
        current = [left] + [0] * (cols - 1)
        base = left * cols
        steps[base] = _DEL
        for right in range(1, cols):
            diagonal = previous[right - 1]
            same = char == hypothesis[right - 1]
            cost = min(previous[right] + 1, current[right - 1] + 1, diagonal + (not same))
            current[right] = cost
            if same and cost == diagonal:
                steps[base + right] = _EQ
            elif cost == diagonal + 1:
                steps[base + right] = _SUB
            elif cost == previous[right] + 1:
                steps[base + right] = _DEL
        previous = current
    return steps


def _common_prefix(left: Sequence[str], right: Sequence[str]) -> int:
    size = 0
    for first, second in zip(left, right, strict=False):
        if first != second:
            break
        size += 1
    return size


def _common_suffix(left: Sequence[str], right: Sequence[str]) -> int:
    size = 0
    limit = min(len(left), len(right))
    while size < limit and left[len(left) - 1 - size] == right[len(right) - 1 - size]:
        size += 1
    return size


def _rate(distance: int, length: int) -> float | None:
    if length == 0:
        return None
    return distance / length


def _multiset_delta(reference: list[str], hypothesis: list[str]) -> tuple[int, int]:
    pool: dict[str, int] = {}
    for word in hypothesis:
        pool[word] = pool.get(word, 0) + 1
    missing = 0
    for word in reference:
        if pool.get(word, 0):
            pool[word] -= 1
        else:
            missing += 1
    return missing, sum(pool.values())
