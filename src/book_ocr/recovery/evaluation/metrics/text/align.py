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

    A common prefix and suffix never change the distance, so they are trimmed first. The rest
    is the bit-parallel form of the same recurrence (Myers 1999, in Hyyro's global form): one
    column of the grid is an integer, so a page of several thousand characters costs one pass.
    """
    if reference == hypothesis:
        return 0
    head = _common_prefix(reference, hypothesis)
    tail = _common_suffix(reference[head:], hypothesis[head:])
    reference = reference[head : len(reference) - tail]
    hypothesis = hypothesis[head : len(hypothesis) - tail]
    return _bit_parallel(reference, hypothesis)


def _bit_parallel(reference: Sequence[str], hypothesis: Sequence[str]) -> int:
    if len(reference) < len(hypothesis):
        reference, hypothesis = hypothesis, reference
    size = len(reference)
    if size == 0:
        return len(hypothesis)
    equal: dict[str, int] = {}
    for index, symbol in enumerate(reference):
        equal[symbol] = equal.get(symbol, 0) | (1 << index)
    mask = (1 << size) - 1
    last = 1 << (size - 1)
    plus, minus, score = mask, 0, size
    for symbol in hypothesis:
        carry = equal.get(symbol, 0) | minus
        diagonal = (((plus + (carry & plus)) & mask) ^ plus) | carry
        down = plus & diagonal
        up = (minus | ~(plus | diagonal)) & mask
        if up & last:
            score += 1
        elif down & last:
            score -= 1
        up = ((up << 1) | 1) & mask
        down = (down << 1) & mask
        minus = up & diagonal
        plus = (down | ~(up | diagonal)) & mask
    return score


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
    band = edit_distance(reference[:left_size], hypothesis[:right_size])
    steps = _steps(reference[:left_size], hypothesis[:right_size], band)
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


def _steps(reference: str, hypothesis: str, band: int) -> bytearray:
    """The backtrace step from every cell, row-major over ``len + 1`` columns.

    Only cells with ``|row - column| <= band`` are computed, where ``band`` is the edit distance:
    a cell costs at least its distance from the main diagonal, so no cell outside the band lies
    on an optimal path or ties a step the backtrace compares. The script is the full grid's.
    """
    cols = len(hypothesis) + 1
    far = len(reference) + cols + 1
    steps = bytearray([_INS]) * ((len(reference) + 1) * cols)
    previous = [right if right <= band else far for right in range(cols)]
    for left in range(1, len(reference) + 1):
        char = reference[left - 1]
        current = [far] * cols
        if left <= band:
            current[0] = left
        base = left * cols
        steps[base] = _DEL
        for right in range(max(1, left - band), min(cols, left + band + 1)):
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
