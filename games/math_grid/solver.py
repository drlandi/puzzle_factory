"""Solver for the math grid game (see games/math_grid/GAME_SPEC.md, Solver section)."""

from __future__ import annotations

from dataclasses import dataclass

from games.math_grid.rules import OPS, MathGridGame, evaluate_row, is_solvable

OP_PAIRS: tuple[tuple[str, str], ...] = tuple(
    (op1, op2) for op1 in OPS for op2 in OPS
)

Move = tuple[int, int, str]


@dataclass(frozen=True)
class Solution:
    moves: tuple[tuple[int, int, str], ...]


def _row_ops(a: int, b: int, c: int, r: int) -> tuple[str, str] | None:
    for op1, op2 in OP_PAIRS:
        if evaluate_row(a, b, c, op1, op2) == r:
            return (op1, op2)
    return None


def solve(level_text: str, max_states: int = 200_000) -> Solution | None:
    """Build a 6-move solution for a solvable level, or None if unsolvable.

    Raises ValueError for an invalid level text. `max_states` is accepted and
    ignored: this solver never searches and never raises SearchLimitError.
    """
    game = MathGridGame(level_text)
    state = game.initial_state()
    if not is_solvable(state):
        return None

    moves: list[Move] = []
    for row_index, (a, b, c, r) in enumerate(state.rows):
        pair = _row_ops(a, b, c, r)
        if pair is None:
            raise ValueError("unsolvable row despite is_solvable")
        op1, op2 = pair
        moves.append((row_index, 0, op1))
        moves.append((row_index, 1, op2))
    return Solution(moves=tuple(moves))
