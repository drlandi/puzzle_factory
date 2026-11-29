"""Shared Sokoban data types. This file is provided to every task; do not rewrite it."""

from dataclasses import dataclass

Cell = tuple[int, int]  # (row, col); row 0 is the top row, col 0 is the leftmost column


class LevelError(ValueError):
    """Raised for an invalid level. `code` says why (see the task text)."""

    def __init__(self, code: str, message: str = "") -> None:
        super().__init__(message or code)
        self.code = code


@dataclass(frozen=True)
class State:
    """A Sokoban position. Floor cells are not stored: a cell is floor if it is not a wall."""

    height: int
    width: int
    walls: frozenset[Cell]
    goals: frozenset[Cell]
    boxes: frozenset[Cell]
    player: Cell
