from dataclasses import dataclass
from typing import Any

from engine.base import Game, IllegalMoveError


@dataclass(frozen=True)
class LightsOutState:
    height: int
    width: int
    lit: frozenset[tuple[int, int]]


class LightsOutGame(Game[LightsOutState, tuple[int, int]]):
    def __init__(self, level_text: str) -> None:
        self._initial_state = self.deserialize(level_text)

    def initial_state(self) -> LightsOutState:
        return self._initial_state

    def legal_moves(self, state: LightsOutState) -> list[tuple[int, int]]:
        return [(r, c) for r in range(state.height) for c in range(state.width)]

    def apply(self, state: LightsOutState, move: Any) -> LightsOutState:
        if not isinstance(move, tuple) or len(move) != 2:
            raise IllegalMoveError("Move must be a tuple of two ints.")

        r, c = move
        # In Python, bool is a subclass of int, so we must check types explicitly.
        if not isinstance(r, int) or isinstance(r, bool) or not isinstance(c, int) or isinstance(c, bool):
            raise IllegalMoveError("Move coordinates must be integers.")

        if not (0 <= r < state.height and 0 <= c < state.width):
            raise IllegalMoveError("Move out of bounds.")

        new_lit = set(state.lit)
        for dr, dc in [(0, 0), (-1, 0), (1, 0), (0, -1), (0, 1)]:
            nr, nc = r + dr, c + dc
            if 0 <= nr < state.height and 0 <= nc < state.width:
                target = (nr, nc)
                if target in new_lit:
                    new_lit.remove(target)
                else:
                    new_lit.add(target)
        return LightsOutState(state.height, state.width, frozenset(new_lit))

    def is_won(self, state: LightsOutState) -> bool:
        return len(state.lit) == 0

    def serialize(self, state: LightsOutState) -> str:
        rows = []
        for r in range(state.height):
            row = "".join("1" if (r, c) in state.lit else "0" for c in range(state.width))
            rows.append(row)
        return "\n".join(rows)

    def deserialize(self, text: str) -> LightsOutState:
        lines = [line for line in text.splitlines() if line.strip()]
        if not lines:
            raise ValueError("Empty or invalid level.")

        height = len(lines)
        width = len(lines[0])
        if not (1 <= height <= 9 and 1 <= width <= 9):
            raise ValueError("Dimensions must be 1-9.")

        lit = set()
        for r, line in enumerate(lines):
            if len(line) != width:
                raise ValueError("Inconsistent row lengths.")
            for c, char in enumerate(line):
                if char == "1":
                    lit.add((r, c))
                elif char == "0":
                    continue
                else:
                    raise ValueError("Invalid character in level.")
        return LightsOutState(height, width, frozenset(lit))
