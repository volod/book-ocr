"""The bit-parallel distance and the banded alignment equal the plain dynamic program.

The plain program here is the definition: every cell, every tie broken as the backtrace
prefers (equal, substitution, deletion, insertion, scanning from the end).
"""

import random

from book_ocr.recovery.evaluation.metrics.text.align import alignment, edit_distance


def _plain_distance(left: list[str] | str, right: list[str] | str) -> int:
    previous = list(range(len(right) + 1))
    for row, item in enumerate(left, 1):
        current = [row]
        for col, other in enumerate(right, 1):
            current.append(
                min(previous[col] + 1, current[col - 1] + 1, previous[col - 1] + (item != other))
            )
        previous = current
    return previous[-1]


def _plain_alignment(left: str, right: str) -> list[tuple[str, int, int]]:
    cost = _grid(left, right)
    script: list[tuple[str, int, int]] = []
    row, col = len(left), len(right)
    while row or col:
        op, row, col = _back_step(cost, left, right, row, col)
        script.append(op)
    script.reverse()
    return script


def _grid(left: str, right: str) -> list[list[int]]:
    cost = [[row + col for col in range(len(right) + 1)] for row in range(len(left) + 1)]
    for row in range(1, len(left) + 1):
        for col in range(1, len(right) + 1):
            cost[row][col] = min(
                cost[row - 1][col] + 1,
                cost[row][col - 1] + 1,
                cost[row - 1][col - 1] + (left[row - 1] != right[col - 1]),
            )
    return cost


def _back_step(
    cost: list[list[int]], left: str, right: str, row: int, col: int
) -> tuple[tuple[str, int, int], int, int]:
    """One backtrace step, preferring equal, then substitution, deletion, insertion."""
    here = cost[row][col]
    diagonal = row > 0 and col > 0
    if diagonal and left[row - 1] == right[col - 1] and here == cost[row - 1][col - 1]:
        return ("eq", row - 1, col - 1), row - 1, col - 1
    if diagonal and here == cost[row - 1][col - 1] + 1:
        return ("sub", row - 1, col - 1), row - 1, col - 1
    if row and here == cost[row - 1][col] + 1:
        return ("del", row - 1, -1), row - 1, col
    return ("ins", -1, col - 1), row, col - 1


def _pairs(seed: int, count: int) -> list[tuple[str, str]]:
    rng = random.Random(seed)
    found = []
    for trial in range(count):
        alphabet = "ab" if trial % 3 == 0 else "ab-.1l "
        left = "".join(rng.choice(alphabet) for _ in range(rng.randint(0, 30)))
        if trial % 2:
            cut = rng.randint(0, len(left))
            noise = "".join(rng.choice(alphabet) for _ in range(rng.randint(0, 5)))
            right = left[:cut] + noise + left[rng.randint(cut, len(left)) :]
        else:
            right = "".join(rng.choice(alphabet) for _ in range(rng.randint(0, 30)))
        found.append((left, right))
    return found


def test_the_bit_parallel_distance_is_the_plain_distance_on_characters_and_words() -> None:
    for left, right in _pairs(0, 600):
        assert edit_distance(left, right) == _plain_distance(left, right)
        assert edit_distance(left.split(), right.split()) == _plain_distance(
            left.split(), right.split()
        )


def test_the_banded_alignment_is_the_plain_alignment() -> None:
    for left, right in _pairs(1, 400):
        assert alignment(left, right) == _plain_alignment(left, right)
