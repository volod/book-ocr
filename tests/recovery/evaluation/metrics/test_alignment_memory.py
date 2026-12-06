"""The edit script is the full-matrix backtrace's, at one byte per cell instead of gigabytes."""

import random
import tracemalloc

from book_ocr.recovery.evaluation.metrics.text.align import alignment, edit_distance

# A real handbook page runs to several thousand characters. The old grid held a Python int per
# cell, about 36 bytes (54 MB here), and ran out of memory on the 25-page pilot; one byte a cell is
# 1.4 MB here.
_LONG = 1200
_PEAK_BYTES = 8 * 1024 * 1024


def _matrix(reference: str, hypothesis: str) -> list[list[int]]:
    rows, cols = len(reference) + 1, len(hypothesis) + 1
    cost = [
        [left if right == 0 else right if left == 0 else 0 for right in range(cols)]
        for left in range(rows)
    ]
    for left in range(1, rows):
        for right in range(1, cols):
            replace = cost[left - 1][right - 1] + (reference[left - 1] != hypothesis[right - 1])
            cost[left][right] = min(cost[left - 1][right] + 1, cost[left][right - 1] + 1, replace)
    return cost


def _step(cost: list[list[int]], same: bool, left: int, right: int) -> str:
    """The previous backtrace's choice: equal, then substitution, then deletion, then insertion."""
    here = cost[left][right]
    diagonal = cost[left - 1][right - 1] if left and right else None
    if diagonal is not None and here == diagonal and same:
        return "eq"
    if diagonal is not None and here == diagonal + 1:
        return "sub"
    if left and here == cost[left - 1][right] + 1:
        return "del"
    return "ins"


def _matrix_script(reference: str, hypothesis: str) -> list[tuple[str, int, int]]:
    """The previous implementation: the whole cost grid, then a backtrace from the end."""
    if reference == hypothesis:
        return [("eq", index, index) for index in range(len(reference))]
    cost = _matrix(reference, hypothesis)
    script = []
    left, right = len(reference), len(hypothesis)
    while left or right:
        same = bool(left and right) and reference[left - 1] == hypothesis[right - 1]
        op = _step(cost, same, left, right)
        script.append((op, left - 1 if op != "ins" else -1, right - 1 if op != "del" else -1))
        left -= op != "ins"
        right -= op != "del"
    script.reverse()
    return script


def _strings(rng: random.Random) -> tuple[str, str]:
    alphabet = "ab 5S-."
    reference = "".join(rng.choice(alphabet) for _ in range(rng.randint(0, 14)))
    hypothesis = list(reference)
    for _ in range(rng.randint(0, 5)):
        at = rng.randint(0, len(hypothesis))
        action = rng.choice(("insert", "delete", "replace"))
        if action == "insert" or not hypothesis:
            hypothesis.insert(at, rng.choice(alphabet))
        elif action == "delete":
            hypothesis.pop(min(at, len(hypothesis) - 1))
        else:
            hypothesis[min(at, len(hypothesis) - 1)] = rng.choice(alphabet)
    return reference, "".join(hypothesis)


def test_the_edit_script_matches_the_full_matrix_backtrace() -> None:
    rng = random.Random(20261129)
    for _ in range(3000):
        reference, hypothesis = _strings(rng)
        expected = _matrix_script(reference, hypothesis)
        assert alignment(reference, hypothesis) == expected, (reference, hypothesis)
        changes = sum(op != "eq" for op, _left, _right in expected)
        assert edit_distance(reference, hypothesis) == changes


def test_a_page_length_alignment_stays_small() -> None:
    rng = random.Random(7)
    reference = "".join(rng.choice("abcdefgh ") for _ in range(_LONG))
    hypothesis = "".join(rng.choice("abcdefgh ") for _ in range(_LONG))
    tracemalloc.start()
    try:
        script = alignment(reference, hypothesis)
        _current, peak = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()
    assert peak < _PEAK_BYTES
    assert sum(op != "del" for op, _l, _r in script) == _LONG
    assert sum(op != "ins" for op, _l, _r in script) == _LONG
