"""Latin square rules: state, moves, win condition, serialization. Pure functions, no I/O."""

from dataclasses import dataclass
from typing import Any

from engine.base import Game, IllegalMoveError

SIZE = 4
CELLS = SIZE * SIZE


@dataclass(frozen=True)
class LatinState:
    """An immutable Latin square board: 16 cells and their fixed flags."""

    cells: tuple[int, ...]
    fixed: tuple[bool, ...]


def _is_int(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _valid_index(index: Any) -> bool:
    return _is_int(index) and 0 <= index < CELLS


def candidates(state: LatinState, index: int) -> list[int]:
    """Values that may be written into cell `index` right now, ascending."""
    if not _valid_index(index):
        raise ValueError(f"invalid cell index: {index!r}")
    if state.fixed[index] or state.cells[index] != 0:
        return []
    row, col = divmod(index, SIZE)
    used: set[int] = set()
    for c in range(SIZE):
        used.add(state.cells[row * SIZE + c])
    for r in range(SIZE):
        used.add(state.cells[r * SIZE + col])
    return [v for v in range(1, SIZE + 1) if v not in used]


def _parse_level(text: str) -> tuple[tuple[int, ...], tuple[bool, ...]]:
    lines = text.split("\n")
    while lines and lines[0] == "":
        lines.pop(0)
    while lines and lines[-1] == "":
        lines.pop()
    if len(lines) != SIZE:
        raise ValueError("level must have exactly 4 rows")
    cells: list[int] = []
    fixed: list[bool] = []
    for line in lines:
        if len(line) != SIZE:
            raise ValueError("every row must have exactly 4 characters")
        for ch in line:
            if ch == ".":
                cells.append(0)
                fixed.append(False)
            elif ch in ("1", "2", "3", "4"):
                cells.append(int(ch))
                fixed.append(True)
            else:
                raise ValueError(f"invalid character in level: {ch!r}")
    for row in range(SIZE):
        seen: set[int] = set()
        for col in range(SIZE):
            v = cells[row * SIZE + col]
            if v != 0:
                if v in seen:
                    raise ValueError("repeated number in a row")
                seen.add(v)
    for col in range(SIZE):
        seen = set()
        for row in range(SIZE):
            v = cells[row * SIZE + col]
            if v != 0:
                if v in seen:
                    raise ValueError("repeated number in a column")
                seen.add(v)
    return tuple(cells), tuple(fixed)


class LatinGame(Game[LatinState, tuple[int, int]]):
    """The Latin square game for one level."""

    def __init__(self, level_text: str) -> None:
        cells, fixed = _parse_level(level_text)
        self._initial = LatinState(cells=cells, fixed=fixed)

    def initial_state(self) -> LatinState:
        return self._initial

    def legal_moves(self, state: LatinState) -> list[tuple[int, int]]:
        moves: list[tuple[int, int]] = []
        for index in range(CELLS):
            for value in candidates(state, index):
                moves.append((index, value))
        return moves

    def apply(self, state: LatinState, move: tuple[int, int]) -> LatinState:
        if not isinstance(move, tuple) or len(move) != 2:
            raise IllegalMoveError(f"illegal move: {move!r}")
        index, value = move
        if not _valid_index(index):
            raise IllegalMoveError(f"illegal move: {move!r}")
        if not _is_int(value) or not 1 <= value <= SIZE:
            raise IllegalMoveError(f"illegal move: {move!r}")
        if state.fixed[index] or state.cells[index] != 0:
            raise IllegalMoveError(f"illegal move: {move!r}")
        if value not in candidates(state, index):
            raise IllegalMoveError(f"illegal move: {move!r}")
        cells = list(state.cells)
        cells[index] = value
        return LatinState(cells=tuple(cells), fixed=state.fixed)

    def is_won(self, state: LatinState) -> bool:
        return all(v != 0 for v in state.cells)

    def serialize(self, state: LatinState) -> str:
        rows: list[str] = []
        for row in range(SIZE):
            chars: list[str] = []
            for col in range(SIZE):
                v = state.cells[row * SIZE + col]
                chars.append(str(v) if v != 0 else ".")
            rows.append("".join(chars))
        return "\n".join(rows)

    def deserialize(self, text: str) -> LatinState:
        cells, fixed = _parse_level(text)
        return LatinState(cells=cells, fixed=fixed)
