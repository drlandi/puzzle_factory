from dataclasses import dataclass
from typing import Final

from engine.base import Game, IllegalMoveError


@dataclass(frozen=True)
class SlidingState:
    height: int
    width: int
    tiles: tuple[int, ...]


def is_solvable(state: SlidingState) -> bool:
    tiles = [t for t in state.tiles if t != 0]
    inversions = 0
    for i in range(len(tiles)):
        for j in range(i + 1, len(tiles)):
            if tiles[i] > tiles[j]:
                inversions += 1

    if state.width % 2 != 0:
        return inversions % 2 == 0

    # For even width, row counted from bottom (bottom=1)
    empty_idx = state.tiles.index(0)
    row_from_top = empty_idx // state.width
    row_from_bottom = state.height - row_from_top
    return (inversions + row_from_bottom) % 2 != 0


class SlidingGame(Game[SlidingState, str]):
    def __init__(self, level_text: str) -> None:
        self._initial: Final = self.deserialize(level_text)

    def initial_state(self) -> SlidingState:
        return self._initial

    def legal_moves(self, state: SlidingState) -> list[str]:
        idx = state.tiles.index(0)
        row, col = divmod(idx, state.width)
        moves: list[str] = []
        if row > 0:
            moves.append("U")
        if row < state.height - 1:
            moves.append("D")
        if col > 0:
            moves.append("L")
        if col < state.width - 1:
            moves.append("R")
        return moves

    def apply(self, state: SlidingState, move: str) -> SlidingState:
        if not isinstance(move, str) or move not in ("U", "D", "L", "R"):
            raise IllegalMoveError("Invalid move")
        
        idx = state.tiles.index(0)
        row, col = divmod(idx, state.width)
        
        target = idx
        if move == "U":
            if row == 0: raise IllegalMoveError("Off board")
            target -= state.width
        elif move == "D":
            if row == state.height - 1: raise IllegalMoveError("Off board")
            target += state.width
        elif move == "L":
            if col == 0: raise IllegalMoveError("Off board")
            target -= 1
        elif move == "R":
            if col == state.width - 1: raise IllegalMoveError("Off board")
            target += 1
            
        new_tiles = list(state.tiles)
        new_tiles[idx], new_tiles[target] = new_tiles[target], new_tiles[idx]
        return SlidingState(state.height, state.width, tuple(new_tiles))

    def is_won(self, state: SlidingState) -> bool:
        n = state.height * state.width
        expected = tuple(list(range(1, n)) + [0])
        return state.tiles == expected

    def serialize(self, state: SlidingState) -> str:
        rows = []
        for r in range(state.height):
            start = r * state.width
            row_tiles = state.tiles[start : start + state.width]
            rows.append(" ".join(str(t) if t != 0 else "." for t in row_tiles))
        return "\n".join(rows)

    def deserialize(self, text: str) -> SlidingState:
        lines = text.split("\n")
        while lines and lines[0] == "":
            lines.pop(0)
        while lines and lines[-1] == "":
            lines.pop()
        if not lines:
            raise ValueError("Invalid format")
        
        grid = []
        for line in lines:
            if "  " in line or line.startswith(" ") or line.endswith(" "):
                raise ValueError("Invalid spacing")
            parts = line.split(" ")
            grid.append(parts)
            
        height = len(grid)
        width = len(grid[0])
        if not (2 <= height <= 4) or not (2 <= width <= 4):
            raise ValueError("Invalid dimensions")
            
        seen = set[int]()
        has_empty = False
        all_tiles = []
        for row in grid:
            if len(row) != width:
                raise ValueError("Ragged grid")
            for cell in row:
                if cell == ".":
                    if has_empty: raise ValueError("Multiple empty")
                    has_empty = True
                    all_tiles.append(0)
                elif cell.isascii() and cell.isdigit() and (cell == "0" or not cell.startswith("0")):
                    val = int(cell)
                    if val == 0 or val >= height * width or val in seen:
                        raise ValueError("Invalid tile")
                    seen.add(val)
                    all_tiles.append(val)
                else:
                    raise ValueError("Invalid characters")
        
        if not has_empty:
            raise ValueError("No empty cell")
        return SlidingState(height, width, tuple(all_tiles))
